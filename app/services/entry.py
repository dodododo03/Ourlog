"""일기 로직. 모든 쿼리에 user_id 조건을 건다."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import Row, delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import utcnow
from app.errors import AppError
from app.models import Entry, User
from app.schemas.entry import EntryResponse, EntryWrite

MIN_DATE = date(1900, 1, 1)


def _find(db: Session, user_id: int, entry_date: date) -> Entry | None:
    return db.scalar(
        select(Entry).where(Entry.user_id == user_id, Entry.entry_date == entry_date)
    )


def _lock_user(db: Session, user_id: int) -> None:
    """한 사용자의 일기 쓰기를 차례대로 처리한다. 다른 사용자는 기다리지 않는다.

    같은 날짜의 생성과 삭제가 겹치면 InnoDB 인덱스 잠금끼리 교착이 생길 수 있어서,
    모든 쓰기가 같은 행을 먼저 잠그게 한다. 잠금은 commit이나 rollback 때 풀린다.
    """
    db.execute(select(User.id).where(User.id == user_id).with_for_update())


def _not_found() -> AppError:
    return AppError(404, "ENTRY_NOT_FOUND", "이 날짜의 일기가 없습니다.")


def _conflict(db: Session, user_id: int, entry_date: date) -> AppError:
    current = _find(db, user_id, entry_date)
    body = EntryResponse.model_validate(current).model_dump(mode="json") if current else None
    db.rollback()  # 응답을 보내는 동안 잠금을 쥐고 있지 않게 바로 푼다.
    message = (
        "다른 곳에서 먼저 저장된 일기가 있습니다."
        if body
        else "다른 곳에서 삭제된 일기입니다."
    )
    return AppError(409, "VERSION_CONFLICT", message, extra={"current": body})


def list_month(db: Session, user_id: int, month: str) -> Sequence[Row]:
    first = date.fromisoformat(f"{month}-01")
    next_first = (first + timedelta(days=31)).replace(day=1)
    # 달력에는 본문이 필요 없으므로 있는지만 가져온다.
    return db.execute(
        select(Entry.entry_date, Entry.mood, Entry.content.is_not(None).label("has_content"))
        .where(
            Entry.user_id == user_id,
            Entry.entry_date >= first,
            Entry.entry_date < next_first,
        )
        .order_by(Entry.entry_date)
    ).all()


def search(
    db: Session, user_id: int, q: str, page: int, size: int
) -> tuple[Sequence[Entry], int]:
    # autoescape가 검색어의 %와 _를 이스케이프한다.
    conditions = (Entry.user_id == user_id, Entry.content.contains(q, autoescape=True))
    total = db.scalar(select(func.count()).select_from(Entry).where(*conditions))
    items = db.scalars(
        select(Entry)
        .where(*conditions)
        .order_by(Entry.entry_date.desc())
        .limit(size)
        .offset((page - 1) * size)
    ).all()
    return items, total


def get(db: Session, user_id: int, entry_date: date) -> Entry:
    entry = _find(db, user_id, entry_date)
    if entry is None:
        raise _not_found()
    return entry


def save(
    db: Session, user_id: int, entry_date: date, data: EntryWrite
) -> tuple[Entry, bool]:
    """저장한 일기와 새로 만들었는지 여부를 돌려준다."""
    # 가장 빠른 시간대(UTC+14)의 오늘은 UTC로 내일일 수 있다.
    latest = datetime.now(UTC).date() + timedelta(days=1)
    if not MIN_DATE <= entry_date <= latest:
        raise AppError(422, "INVALID_ENTRY_DATE", "일기를 쓸 수 없는 날짜입니다.")
    _lock_user(db, user_id)
    if data.version is None:
        return _create(db, user_id, entry_date, data), True
    return _update(db, user_id, entry_date, data), False


def _create(db: Session, user_id: int, entry_date: date, data: EntryWrite) -> Entry:
    if _find(db, user_id, entry_date) is not None:
        raise _conflict(db, user_id, entry_date)
    entry = Entry(
        user_id=user_id, entry_date=entry_date, mood=data.mood.value, content=data.content
    )
    db.add(entry)
    try:
        db.commit()
    except IntegrityError:
        # 잠금 덕분에 보통은 오지 않지만, 하루 하나는 UNIQUE가 최종 보장한다.
        db.rollback()
        raise _conflict(db, user_id, entry_date) from None
    return entry


def _update(db: Session, user_id: int, entry_date: date, data: EntryWrite) -> Entry:
    values = {"mood": data.mood.value, "version": Entry.version + 1, "updated_at": utcnow()}
    if "content" in data.model_fields_set:
        values["content"] = data.content
    # 버전 확인과 수정을 한 문장으로 해서 그 사이에 다른 요청이 끼어들지 못하게 한다.
    result = db.execute(
        update(Entry)
        .where(
            Entry.user_id == user_id,
            Entry.entry_date == entry_date,
            Entry.version == data.version,
        )
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:
        raise _conflict(db, user_id, entry_date)
    # 커밋 전에는 행이 잠겨 있어 방금 저장한 내용이 그대로 읽힌다.
    entry = _find(db, user_id, entry_date)
    db.commit()
    return entry


def remove(db: Session, user_id: int, entry_date: date) -> None:
    _lock_user(db, user_id)
    result = db.execute(
        delete(Entry).where(Entry.user_id == user_id, Entry.entry_date == entry_date)
    )
    db.commit()
    if result.rowcount == 0:
        raise _not_found()
