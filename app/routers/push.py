import secrets
from typing import Annotated

from fastapi import APIRouter, Header

from app.config import get_settings
from app.dependencies import CurrentUser, DbSession
from app.errors import AppError
from app.schemas.push import PushDevice, PushInfo, PushSettings, PushUpdate, ReminderResult
from app.services import push as push_service

router = APIRouter(prefix="/api/push", tags=["push"])
cron_router = APIRouter(prefix="/api/cron", include_in_schema=False)


@router.get("")
def get_info(user: CurrentUser) -> PushInfo:
    return PushInfo(public_key=push_service.public_key())


# 기기 주소는 비밀이라 접근 로그에 남는 URL 대신 본문으로 받는다.
@router.post("/status")
def get_status(data: PushDevice, user: CurrentUser, db: DbSession) -> PushSettings:
    return push_service.get_settings_of(db, user.id, data.endpoint)


@router.put("")
def save(data: PushUpdate, user: CurrentUser, db: DbSession) -> PushSettings:
    """이 기기가 받을 알림을 정한다. 둘 다 끄면 기기를 지운다."""
    return push_service.save(db, user.id, data)


@cron_router.get("/reminders")
def send_reminders(
    db: DbSession, authorization: Annotated[str, Header()] = ""
) -> ReminderResult:
    """Vercel이 매일 저녁 부른다. CRON_SECRET을 모르면 실행할 수 없다."""
    secret = get_settings().cron_secret
    expected = f"Bearer {secret.get_secret_value()}" if secret else ""
    if not secret or not secrets.compare_digest(authorization.encode(), expected.encode()):
        raise AppError(401, "UNAUTHENTICATED", "실행할 수 없습니다.")
    return ReminderResult(devices=push_service.send_reminders(db))
