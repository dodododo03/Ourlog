"""닫힌 공간에서 내가 쓴 일기. 상대가 쓴 것은 보여주지 않는다."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Couple, Entry
from app.schemas.entry import ArchivedEntry
from app.services import photo as photo_service
from app.services.couple import transaction
from app.services.entry import NEWEST_FIRST, not_found, photo_not_found, to_photo


def _mine(user_id: int) -> tuple:
    closed = select(Couple.id).where(Couple.ended_at.is_not(None))
    return Entry.author_id == user_id, Entry.couple_id.in_(closed)


def list_entries(
    db: Session, user_id: int, page: int, size: int
) -> tuple[list[ArchivedEntry], int]:
    total = db.scalar(select(func.count()).select_from(Entry).where(*_mine(user_id)))
    entries = db.scalars(
        select(Entry)
        .where(*_mine(user_id))
        .order_by(*NEWEST_FIRST)
        .limit(size)
        .offset((page - 1) * size)
    )
    items = [
        ArchivedEntry(
            id=entry.id,
            entry_date=entry.entry_date,
            mood=entry.mood,
            title=entry.title,
            content=entry.content,
            photo=to_photo(entry, "/api/archive"),
            created_at=entry.created_at,
        )
        for entry in entries
    ]
    return items, total


def _find(db: Session, user_id: int, entry_id: UUID, lock: bool = False) -> Entry:
    query = select(Entry).where(Entry.id == entry_id, *_mine(user_id))
    entry = db.scalar(query.with_for_update() if lock else query)
    if entry is None:
        raise not_found()
    return entry


def photo_name(db: Session, user_id: int, entry_id: UUID) -> str:
    name = _find(db, user_id, entry_id).photo_path
    if name is None:
        raise photo_not_found()
    return name


def remove(db: Session, user_id: int, entry_id: UUID) -> None:
    with transaction(db):
        entry = _find(db, user_id, entry_id, lock=True)
        photo = entry.photo_path
        db.delete(entry)
    photo_service.remove(photo)
