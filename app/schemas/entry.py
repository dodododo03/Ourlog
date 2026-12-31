import re
from datetime import date
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from app.models import Mood
from app.schemas.common import UtcDatetime, nfc


def _require_iso_date(value: object) -> object:
    # Pydantic은 "1767225600" 같은 숫자도 날짜로 받으므로 형식을 먼저 확인한다.
    if isinstance(value, str) and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("YYYY-MM-DD 형식이어야 합니다.")
    return value


EntryDate = Annotated[date, BeforeValidator(_require_iso_date)]
Content = Annotated[str, AfterValidator(nfc), Field(max_length=10_000)]


class EntryWrite(BaseModel):
    mood: Mood
    # 생략하면 기존 본문을 유지하고, null이나 공백뿐인 값이면 지운다.
    content: Annotated[
        Content | None, AfterValidator(lambda v: v if v and v.strip() else None)
    ] = None
    # 마지막으로 받은 버전. 새 일기면 보내지 않는다.
    version: Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)] | None = None


class EntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entry_date: date
    mood: Mood
    content: str | None
    version: int
    created_at: UtcDatetime
    updated_at: UtcDatetime


class MonthItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entry_date: date
    mood: Mood
    has_content: bool


class MonthResponse(BaseModel):
    month: str
    items: list[MonthItem]


class SearchResponse(BaseModel):
    items: list[EntryResponse]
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
