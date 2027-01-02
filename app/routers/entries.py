from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response, UploadFile
from pydantic import AfterValidator, Field, StringConstraints

from app.dependencies import CurrentUser, DbSession
from app.schemas.common import nfc
from app.schemas.entry import (
    ArchiveResponse,
    BackupResponse,
    ConflictResponse,
    EntryCreate,
    EntryResponse,
    EntryUpdate,
    Hearts,
    MonthResponse,
    RecentResponse,
    SearchResponse,
)
from app.services import archive as archive_service
from app.services import entry as entry_service
from app.services import photo as photo_service
from app.services import push as push_service

router = APIRouter(prefix="/api/entries", tags=["entries"])
archive_router = APIRouter(prefix="/api/archive", tags=["archive"])
backup_router = APIRouter(prefix="/api/backup", tags=["backup"])
# 본문 2,000자가 모두 이모지나 제어 문자여도 Vercel의 응답 한도 4.5MB를 넘지 않는 개수
BACKUP_SIZE = 200

Month = Annotated[str, Query(pattern=r"^[12][0-9]{3}-(0[1-9]|1[0-2])$", examples=["2027-01"])]
SearchText = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    AfterValidator(nfc),
    Field(min_length=1, max_length=100),
    Query(),
]
Page = Annotated[int, Query(ge=1, le=100_000)]
Size = Annotated[int, Query(ge=1, le=50)]
IfNoneMatch = Annotated[str | None, Header()]


def _photo_response(db: DbSession, name: str, if_none_match: str | None) -> Response:
    """권한을 확인해 얻은 이름의 사진을 서버가 대신 읽어 준다. 저장소 주소는 밖에 알리지 않는다."""
    db.close()  # 사진을 읽는 동안 DB 연결을 붙잡지 않는다.
    # no-cache: 브라우저가 저장해 두더라도 볼 때마다 권한을 다시 확인하게 한다.
    headers = {
        "ETag": f'"{name}"',
        "Cache-Control": "private, no-cache",
        "X-Content-Type-Options": "nosniff",
    }
    if if_none_match == headers["ETag"]:
        return Response(status_code=304, headers=headers)
    data = photo_service.load(name)
    if data is None:
        raise entry_service.photo_not_found()
    return Response(data, media_type="image/webp", headers=headers)


@router.get("")
def list_month(month: Month, user: CurrentUser, db: DbSession) -> MonthResponse:
    return MonthResponse(month=month, items=entry_service.list_month(db, user.id, month))


# /{entry_id}보다 먼저 등록해야 "recent"와 "search"가 id로 해석되지 않는다.
@router.get("/recent")
def list_recent(
    user: CurrentUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=20)] = 5
) -> RecentResponse:
    return RecentResponse(items=entry_service.list_recent(db, user.id, limit))


@router.get("/search")
def search(
    q: SearchText, user: CurrentUser, db: DbSession, page: Page = 1, size: Size = 20
) -> SearchResponse:
    items, total = entry_service.search(db, user.id, q, page, size)
    return SearchResponse(items=items, page=page, size=size, total=total)


@router.post(
    "",
    status_code=201,
    responses={200: {"model": EntryResponse}, 409: {"model": ConflictResponse}},
)
def create_entry(
    data: EntryCreate, response: Response, user: CurrentUser, db: DbSession
) -> EntryResponse:
    entry, created = entry_service.create(db, user.id, data)
    response.status_code = 201 if created else 200
    if created:
        push_service.notify_partner(db, user.id, entry.id)
    return entry


@router.get("/{entry_id}")
def get_entry(entry_id: UUID, user: CurrentUser, db: DbSession) -> EntryResponse:
    return entry_service.get(db, user.id, entry_id)


@router.patch("/{entry_id}", responses={409: {"model": ConflictResponse}})
def update_entry(
    entry_id: UUID, data: EntryUpdate, user: CurrentUser, db: DbSession
) -> EntryResponse:
    return entry_service.update(db, user.id, entry_id, data)


@router.delete("/{entry_id}", status_code=204)
def delete_entry(entry_id: UUID, user: CurrentUser, db: DbSession) -> None:
    entry_service.remove(db, user.id, entry_id)


@router.put("/{entry_id}/heart")
def add_heart(entry_id: UUID, user: CurrentUser, db: DbSession) -> Hearts:
    return entry_service.set_heart(db, user.id, entry_id, on=True)


@router.delete("/{entry_id}/heart")
def remove_heart(entry_id: UUID, user: CurrentUser, db: DbSession) -> Hearts:
    return entry_service.set_heart(db, user.id, entry_id, on=False)


@router.get("/{entry_id}/photo", response_class=Response)
def get_photo(
    entry_id: UUID, user: CurrentUser, db: DbSession, if_none_match: IfNoneMatch = None
) -> Response:
    return _photo_response(db, entry_service.photo_name(db, user.id, entry_id), if_none_match)


@router.put("/{entry_id}/photo")
def set_photo(
    entry_id: UUID, file: UploadFile, user: CurrentUser, db: DbSession
) -> EntryResponse:
    return entry_service.set_photo(db, user.id, entry_id, file.file, file.size)


@router.delete("/{entry_id}/photo")
def remove_photo(entry_id: UUID, user: CurrentUser, db: DbSession) -> EntryResponse:
    return entry_service.remove_photo(db, user.id, entry_id)


@archive_router.get("")
def list_archive(
    user: CurrentUser, db: DbSession, page: Page = 1, size: Size = 20
) -> ArchiveResponse:
    items, total = archive_service.list_entries(db, user.id, page, size)
    return ArchiveResponse(items=items, page=page, size=size, total=total)


@archive_router.get("/{entry_id}/photo", response_class=Response)
def get_archive_photo(
    entry_id: UUID, user: CurrentUser, db: DbSession, if_none_match: IfNoneMatch = None
) -> Response:
    return _photo_response(db, archive_service.photo_name(db, user.id, entry_id), if_none_match)


@archive_router.delete("/{entry_id}", status_code=204)
def delete_archive(entry_id: UUID, user: CurrentUser, db: DbSession) -> None:
    archive_service.remove(db, user.id, entry_id)


@backup_router.get("")
def backup(user: CurrentUser, db: DbSession, after: UUID | None = None) -> BackupResponse:
    """우리 공간의 일기를 나눠 준다. 사진은 각 일기의 photo.url에서 한 장씩 받는다."""
    items = entry_service.list_for_backup(db, user.id, after, BACKUP_SIZE)
    return BackupResponse(
        items=items, next_after=items[-1].id if len(items) == BACKUP_SIZE else None
    )
