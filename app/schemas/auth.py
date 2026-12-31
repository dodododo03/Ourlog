import unicodedata
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

Email = Annotated[EmailStr, AfterValidator(str.lower)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]
# 맥/iOS는 한글을 자모로 풀어(NFD) 보낼 수 있어 완성형(NFC)으로 통일한 뒤 길이를 잰다.
Nickname = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    AfterValidator(lambda v: unicodedata.normalize("NFC", v)),
    Field(min_length=1, max_length=30),
]
# DB에서 꺼낸 시각에 UTC 표시를 붙여 JSON이 Z로 끝나게 한다.
UtcDatetime = Annotated[datetime, AfterValidator(lambda v: v.replace(tzinfo=UTC))]


class SignupRequest(BaseModel):
    email: Email
    password: NewPassword
    nickname: Nickname


class LoginRequest(BaseModel):
    email: Email
    # 최소 길이는 검사하지 않는다. 최대 길이는 해시 비용을 막기 위해 제한한다.
    password: Annotated[str, StringConstraints(max_length=128)]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    nickname: str
    created_at: UtcDatetime
