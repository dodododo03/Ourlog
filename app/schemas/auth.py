from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.schemas.common import UtcDatetime, nfc

Email = Annotated[EmailStr, AfterValidator(str.lower)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]
Nickname = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    AfterValidator(nfc),
    Field(min_length=1, max_length=30),
]


class SignupRequest(BaseModel):
    email: Email
    password: NewPassword
    nickname: Nickname


class LoginRequest(BaseModel):
    email: Email
    # 최소 길이는 검사하지 않는다. 최대 길이는 해시 비용을 막기 위해 제한한다.
    password: Annotated[str, StringConstraints(max_length=128)]


class ProfileUpdate(BaseModel):
    nickname: Nickname


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    nickname: str
    created_at: UtcDatetime
