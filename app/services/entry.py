"""커플 일기. 모든 쿼리를 내가 속한 공간의 couple_id로 거른다."""

from datetime import date, timedelta
from typing import BinaryIO
from uuid import UUID

from sqlalchemy import Row, Select, delete, exists, func, or_, select
from sqlalchemy.orm import Session

from app.database import utcnow
from app.errors import AppError
from app.models import Entry, Reaction, User
from app.schemas.couple import Member
from app.schemas.entry import (
    EntryCreate,
    EntryResponse,
    EntryUpdate,
    Hearts,
    MonthItem,
    Photo,
)
from app.services import photo as photo_service
from app.services.couple import locked_couple, require_couple_id

NEWEST_FIRST = (Entry.entry_date.desc(), Entry.created_at.desc(), Entry.id)


def not_found() -> AppError:
    return AppError(404, "ENTRY_NOT_FOUND", "일기를 찾을 수 없습니다.")


def photo_not_found() -> AppError:
    return AppError(404, "PHOTO_NOT_FOUND", "사진이 없습니다.")


def to_photo(entry: Entry, base: str) -> Photo | None:
    if entry.photo_path is None:
        return None
    # 사진을 바꾸면 주소도 달라져 브라우저가 옛 사진을 보여주지 않는다.
    return Photo(
        url=f"{base}/{entry.id}/photo?v={entry.photo_path[:8]}",
        width=entry.photo_width,
        height=entry.photo_height,
    )


def _select_entries(couple_id: int, user_id: int) -> Select:
    """일기와 함께 작성자 이름, 하트 수, 내가 하트를 눌렀는지를 한 번에 가져온다."""
    count = (
        select(func.count())
        .select_from(Reaction)
        .where(Reaction.entry_id == Entry.id)
        .correlate(Entry)
        .scalar_subquery()
    )
    by_me = exists().where(Reaction.entry_id == Entry.id, Reaction.user_id == user_id)
    return (
        select(Entry, User.nickname, count.label("hearts"), by_me.label("by_me"))
        .join(User, User.id == Entry.author_id)
        .where(Entry.couple_id == couple_id)
    )


def _to_response(row: Row, user_id: int) -> EntryResponse:
    entry: Entry = row.Entry
    return EntryResponse(
        id=entry.id,
        entry_date=entry.entry_date,
        mood=entry.mood,
        title=entry.title,
        content=entry.content,
        photo=to_photo(entry, "/api/entries"),
        author=Member(nickname=row.nickname, is_me=entry.author_id == user_id),
        hearts=Hearts(count=row.hearts, by_me=row.by_me),
        version=entry.version,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


def _load(db: Session, couple_id: int, user_id: int, entry_id: UUID) -> EntryResponse:
    row = db.execute(
        _select_entries(couple_id, user_id).where(Entry.id == entry_id)
    ).one_or_none()
    if row is None:
        raise not_found()
    return _to_response(row, user_id)


def list_month(db: Session, user_id: int, month: str) -> list[MonthItem]:
    couple_id = require_couple_id(db, user_id)
    first = date.fromisoformat(f"{month}-01")
    next_first = (first + timedelta(days=31)).replace(day=1)
    # 달력에는 본문이 필요 없으므로 있는지만 가져온다.
    rows = db.execute(
        select(
            Entry.id,
            Entry.entry_date,
            Entry.mood,
            Entry.title,
            Entry.author_id,
            Entry.content.is_not(None).label("has_content"),
            Entry.photo_path.is_not(None).label("has_photo"),
            User.nickname,
        )
        .join(User, User.id == Entry.author_id)
        .where(
            Entry.couple_id == couple_id,
            Entry.entry_date >= first,
            Entry.entry_date < next_first,
        )
        .order_by(Entry.entry_date, Entry.created_at, Entry.id)
    )
    return [
        MonthItem(
            id=row.id,
            entry_date=row.entry_date,
            mood=row.mood,
            title=row.title,
            has_content=row.has_content,
            has_photo=row.has_photo,
            author=Member(nickname=row.nickname, is_me=row.author_id == user_id),
        )
        for row in rows
    ]


def list_recent(db: Session, user_id: int, limit: int) -> list[EntryResponse]:
    couple_id = require_couple_id(db, user_id)
    rows = db.execute(
        _select_entries(couple_id, user_id).order_by(*NEWEST_FIRST).limit(limit)
    )
    return [_to_response(row, user_id) for row in rows]


def search(
    db: Session, user_id: int, q: str, page: int, size: int
) -> tuple[list[EntryResponse], int]:
    couple_id = require_couple_id(db, user_id)
    # autoescape가 검색어의 %와 _를 이스케이프한다.
    matches = or_(
        Entry.title.icontains(q, autoescape=True), Entry.content.icontains(q, autoescape=True)
    )
    total = db.scalar(
        select(func.count()).select_from(Entry).where(Entry.couple_id == couple_id, matches)
    )
    rows = db.execute(
        _select_entries(couple_id, user_id)
        .where(matches)
        .order_by(*NEWEST_FIRST)
        .limit(size)
        .offset((page - 1) * size)
    )
    return [_to_response(row, user_id) for row in rows], total


def list_for_backup(
    db: Session, user_id: int, after: UUID | None, size: int
) -> list[EntryResponse]:
    """공간의 일기를 id 순서로 나눠 준다. 도중에 일기가 늘거나 줄어도 겹치지 않는다."""
    query = _select_entries(require_couple_id(db, user_id), user_id)
    if after is not None:
        query = query.where(Entry.id > after)
    return [_to_response(row, user_id) for row in db.execute(query.order_by(Entry.id).limit(size))]


def get(db: Session, user_id: int, entry_id: UUID) -> EntryResponse:
    return _load(db, require_couple_id(db, user_id), user_id, entry_id)


def create(db: Session, user_id: int, data: EntryCreate) -> tuple[EntryResponse, bool]:
    """저장한 일기와 새로 만들었는지 여부를 돌려준다."""
    with locked_couple(db, user_id) as couple_id:
        entry = db.scalar(
            select(Entry).where(
                Entry.author_id == user_id, Entry.request_id == data.request_id
            )
        )
        if entry is None:
            entry = Entry(couple_id=couple_id, author_id=user_id, **data.model_dump())
            db.add(entry)
            db.flush()
            return _load(db, couple_id, user_id, entry.id), True
        # 응답을 못 받아 다시 보낸 요청이다. 내용이 달라졌으면 조용히 버리지 않고 알린다.
        current = _load(db, couple_id, user_id, entry.id) if entry.couple_id == couple_id else None
        fields = ("entry_date", "mood", "title", "content")
        if current and all(getattr(current, f) == getattr(data, f) for f in fields):
            return current, False
        raise AppError(
            409,
            "REQUEST_ID_REUSED",
            "이미 저장된 일기입니다. 바뀐 내용은 수정으로 저장해 주세요.",
            extra={"current": current.model_dump(mode="json") if current else None},
        )


def _find(db: Session, couple_id: int, entry_id: UUID) -> Entry:
    entry = db.scalar(
        select(Entry)
        .where(Entry.id == entry_id, Entry.couple_id == couple_id)
        .execution_options(populate_existing=True)
    )
    if entry is None:
        raise not_found()
    return entry


def _find_mine(db: Session, couple_id: int, user_id: int, entry_id: UUID) -> Entry:
    entry = _find(db, couple_id, entry_id)
    if entry.author_id != user_id:
        raise AppError(403, "NOT_AUTHOR", "작성한 사람만 바꿀 수 있습니다.")
    return entry


def update(db: Session, user_id: int, entry_id: UUID, data: EntryUpdate) -> EntryResponse:
    with locked_couple(db, user_id) as couple_id:
        entry = _find_mine(db, couple_id, user_id, entry_id)
        # 공간을 잠근 상태라 버전을 확인한 뒤 저장할 때까지 다른 요청이 끼어들지 못한다.
        if entry.version != data.version:
            raise AppError(
                409,
                "VERSION_CONFLICT",
                "다른 곳에서 먼저 수정된 일기입니다.",
                extra={
                    "current": _load(db, couple_id, user_id, entry_id).model_dump(mode="json")
                },
            )
        for field, value in data.model_dump(exclude_unset=True, exclude={"version"}).items():
            setattr(entry, field, value)
        entry.version += 1
        entry.updated_at = utcnow()
        db.flush()
        return _load(db, couple_id, user_id, entry_id)


def remove(db: Session, user_id: int, entry_id: UUID) -> None:
    with locked_couple(db, user_id) as couple_id:
        entry = _find_mine(db, couple_id, user_id, entry_id)
        photo = entry.photo_path
        db.delete(entry)
    photo_service.remove(photo)


def set_heart(db: Session, user_id: int, entry_id: UUID, on: bool) -> Hearts:
    with locked_couple(db, user_id) as couple_id:
        _find(db, couple_id, entry_id)
        mine = (Reaction.entry_id == entry_id, Reaction.user_id == user_id)
        if not on:
            db.execute(delete(Reaction).where(*mine))
        elif db.scalar(select(Reaction.id).where(*mine)) is None:
            db.add(Reaction(entry_id=entry_id, user_id=user_id))
            db.flush()
        return _load(db, couple_id, user_id, entry_id).hearts


def set_photo(
    db: Session, user_id: int, entry_id: UUID, file: BinaryIO, size: int | None
) -> EntryResponse:
    # 오래 걸리는 변환은 잠금 밖에서 하고, 권한은 변환 전과 저장할 때 두 번 확인한다.
    _find_mine(db, require_couple_id(db, user_id), user_id, entry_id)
    db.rollback()
    stored = photo_service.store(file, size)
    try:
        return _replace_photo(db, user_id, entry_id, stored)
    except BaseException:
        photo_service.remove(stored.name)
        raise


def remove_photo(db: Session, user_id: int, entry_id: UUID) -> EntryResponse:
    return _replace_photo(db, user_id, entry_id, None)


def _replace_photo(
    db: Session, user_id: int, entry_id: UUID, stored: photo_service.StoredPhoto | None
) -> EntryResponse:
    with locked_couple(db, user_id) as couple_id:
        entry = _find_mine(db, couple_id, user_id, entry_id)
        old = entry.photo_path
        entry.photo_path, entry.photo_width, entry.photo_height = stored or (None, None, None)
        db.flush()
        response = _load(db, couple_id, user_id, entry_id)
    photo_service.remove(old)  # 커밋한 뒤에 지워야 롤백돼도 사진이 남는다.
    return response


def photo_name(db: Session, user_id: int, entry_id: UUID) -> str:
    entry = _find(db, require_couple_id(db, user_id), entry_id)
    if entry.photo_path is None:
        raise photo_not_found()
    return entry.photo_path
