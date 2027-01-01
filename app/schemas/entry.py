from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.models import Mood
from app.schemas.common import PastDate, UtcDatetime, nfc
from app.schemas.couple import Member

_Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    AfterValidator(nfc),
    Field(max_length=60),
]
_Content = Annotated[str, AfterValidator(nfc), Field(max_length=2_000)]
_blank_to_none = AfterValidator(lambda v: v if v and v.strip() else None)
Title = Annotated[_Title | None, _blank_to_none]
Content = Annotated[_Content | None, _blank_to_none]


class EntryCreate(BaseModel):
    # 저장 버튼을 누를 때 클라이언트가 만드는 UUID. 다시 보낼 때는 같은 값을 쓴다.
    request_id: UUID
    entry_date: PastDate
    mood: Mood
    title: Title = None
    content: Content = None


class EntryUpdate(BaseModel):
    """생략한 필드는 그대로 둔다. title과 content는 null로 지울 수 있다."""

    version: Annotated[int, Field(strict=True, ge=1)]
    # 기본값은 "생략됨"을 뜻할 뿐이고, null을 직접 보내면 422다.
    entry_date: PastDate = Field(default=None)
    mood: Mood = Field(default=None)
    title: Title = None
    content: Content = None


class Photo(BaseModel):
    url: str
    width: int
    height: int


class Hearts(BaseModel):
    count: int
    by_me: bool


class EntryResponse(BaseModel):
    id: UUID
    entry_date: date
    mood: Mood
    title: str | None
    content: str | None
    photo: Photo | None
    author: Member
    hearts: Hearts
    version: int
    created_at: UtcDatetime
    updated_at: UtcDatetime


class MonthItem(BaseModel):
    id: UUID
    entry_date: date
    mood: Mood
    title: str | None
    has_content: bool
    has_photo: bool
    author: Member


class MonthResponse(BaseModel):
    month: str
    items: list[MonthItem]


class RecentResponse(BaseModel):
    items: list[EntryResponse]


class BackupResponse(BaseModel):
    items: list[EntryResponse]
    next_after: UUID | None  # 다음 요청의 after. null이면 끝이다.


class SearchResponse(BaseModel):
    items: list[EntryResponse]
    page: int
    size: int
    total: int


class ArchivedEntry(BaseModel):
    id: UUID
    entry_date: date
    mood: Mood
    title: str | None
    content: str | None
    photo: Photo | None
    created_at: UtcDatetime


class ArchiveResponse(BaseModel):
    items: list[ArchivedEntry]
    page: int
    size: int
    total: int


class ConflictResponse(BaseModel):
    """409 응답의 문서용 스키마"""

    class Error(BaseModel):
        code: str
        message: str

    error: Error
    current: EntryResponse | None
