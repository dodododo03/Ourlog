from typing import Annotated
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, Field

# 서버가 이 주소로 요청을 보내므로, 브라우저 회사의 알림 서버가 아니면 받지 않는다.
PUSH_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com")
PUSH_HOST_SUFFIXES = (".push.apple.com", ".notify.windows.com")


def _push_service(value: str) -> str:
    url = urlsplit(value)
    host = url.hostname or ""
    if url.scheme != "https" or url.netloc != host or not (
        host in PUSH_HOSTS or host.endswith(PUSH_HOST_SUFFIXES)
    ):
        raise ValueError("지원하지 않는 알림 주소입니다.")
    return value


Endpoint = Annotated[
    str, Field(max_length=1000, pattern=r"^[\x21-\x7e]+$"), AfterValidator(_push_service)
]


class PushKeys(BaseModel):
    p256dh: str = Field(pattern=r"^[A-Za-z0-9_-]{87}=?$")
    auth: str = Field(pattern=r"^[A-Za-z0-9_-]{22}(==)?$")


class PushSettings(BaseModel):
    reminder: bool
    partner: bool


class PushUpdate(PushSettings):
    endpoint: Endpoint
    keys: PushKeys


class PushDevice(BaseModel):
    endpoint: Endpoint


class PushInfo(BaseModel):
    public_key: str | None


class ReminderResult(BaseModel):
    devices: int
