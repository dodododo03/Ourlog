from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import AfterValidator, Field, StringConstraints

from app.dependencies import CurrentUser, DbSession
from app.models import Entry
from app.schemas.common import nfc
from app.schemas.entry import (
    ConflictResponse,
    EntryDate,
    EntryResponse,
    EntryWrite,
    MonthItem,
    MonthResponse,
    SearchResponse,
)
from app.services import entry as entry_service

router = APIRouter(prefix="/api/entries", tags=["entries"])

Month = Annotated[str, Query(pattern=r"^[12][0-9]{3}-(0[1-9]|1[0-2])$", examples=["2027-01"])]
SearchText = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    AfterValidator(nfc),
    Field(min_length=1, max_length=100),
    Query(),
]


@router.get("", response_model=MonthResponse)
def list_month(month: Month, user: CurrentUser, db: DbSession) -> MonthResponse:
    rows = entry_service.list_month(db, user.id, month)
    return MonthResponse(month=month, items=[MonthItem.model_validate(r) for r in rows])


# /{entry_date}보다 먼저 등록해야 "search"가 날짜로 해석되지 않는다.
@router.get("/search", response_model=SearchResponse)
def search(
    q: SearchText,
    user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> SearchResponse:
    items, total = entry_service.search(db, user.id, q, page, size)
    return SearchResponse(
        items=[EntryResponse.model_validate(i) for i in items],
        page=page,
        size=size,
        total=total,
    )


@router.get("/{entry_date}", response_model=EntryResponse)
def get_entry(entry_date: EntryDate, user: CurrentUser, db: DbSession) -> Entry:
    return entry_service.get(db, user.id, entry_date)


@router.put(
    "/{entry_date}",
    response_model=EntryResponse,
    responses={201: {"model": EntryResponse}, 409: {"model": ConflictResponse}},
)
def save_entry(
    entry_date: EntryDate,
    data: EntryWrite,
    response: Response,
    user: CurrentUser,
    db: DbSession,
) -> Entry:
    entry, created = entry_service.save(db, user.id, entry_date, data)
    response.status_code = 201 if created else 200
    return entry


@router.delete("/{entry_date}", status_code=204)
def delete_entry(entry_date: EntryDate, user: CurrentUser, db: DbSession) -> None:
    entry_service.remove(db, user.id, entry_date)
