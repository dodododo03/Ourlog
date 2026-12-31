from datetime import date
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.schemas.common import PastDate, UtcDatetime


class CoupleCreate(BaseModel):
    started_on: PastDate | None = None


class CoupleUpdate(BaseModel):
    started_on: PastDate | None  # 필수. null을 보내면 지운다.


class Member(BaseModel):
    nickname: str
    is_me: bool


class CoupleResponse(BaseModel):
    started_on: date | None
    members: list[Member]


class InviteToken(BaseModel):
    token: Annotated[str, StringConstraints(min_length=1, max_length=100)]


class InviteCreated(BaseModel):
    token: str
    expires_at: UtcDatetime


class InviteInfo(BaseModel):
    inviter_nickname: str
    expires_at: UtcDatetime
