"""웹 푸시 알림. 잠금 화면에 보일 수 있으므로 일기 내용과 이름은 넣지 않는다."""

import base64
import json
import logging
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta, timezone
from functools import lru_cache
from uuid import UUID

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid
from pywebpush import WebPushException, webpush
from sqlalchemy import delete, exists, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import utcnow
from app.models import CoupleMember, Entry, PushSubscription
from app.schemas.push import PushSettings, PushUpdate

logger = logging.getLogger("uvicorn.error")

KST = timezone(timedelta(hours=9))
MAX_DEVICES = 10
TIMEOUT = 5  # 초. 알림 서버가 느려도 일기 저장을 오래 붙잡지 않는다.


def _private_key() -> str | None:
    key = get_settings().vapid_private_key
    return key.get_secret_value() if key else None


@lru_cache
def _public_key(private_key: str) -> str:
    point = Vapid.from_string(private_key).public_key.public_bytes(
        Encoding.X962, PublicFormat.UncompressedPoint
    )
    return base64.urlsafe_b64encode(point).rstrip(b"=").decode()


def public_key() -> str | None:
    """브라우저가 구독할 때 쓰는 공개 키. 서버에 키가 없으면 None."""
    key = _private_key()
    return _public_key(key) if key else None


def get_settings_of(db: Session, user_id: int, endpoint: str) -> PushSettings:
    row = db.execute(
        select(PushSubscription.reminder, PushSubscription.partner).where(
            PushSubscription.endpoint == endpoint, PushSubscription.user_id == user_id
        )
    ).one_or_none()
    return PushSettings(reminder=bool(row and row.reminder), partner=bool(row and row.partner))


def save(db: Session, user_id: int, data: PushUpdate) -> PushSettings:
    if not data.reminder and not data.partner:
        db.execute(
            delete(PushSubscription).where(
                PushSubscription.endpoint == data.endpoint, PushSubscription.user_id == user_id
            )
        )
    else:
        # 같은 기기에서 다른 계정으로 켜면 그 계정의 기기가 된다.
        values = {
            "user_id": user_id,
            "p256dh": data.keys.p256dh,
            "auth": data.keys.auth,
            "reminder": data.reminder,
            "partner": data.partner,
        }
        db.execute(
            insert(PushSubscription)
            .values(endpoint=data.endpoint, created_at=utcnow(), **values)
            .on_conflict_do_update(index_elements=["endpoint"], set_=values)
        )
        newest = (
            select(PushSubscription.id)
            .where(PushSubscription.user_id == user_id)
            .order_by(PushSubscription.created_at.desc(), PushSubscription.id.desc())
            .limit(MAX_DEVICES)
        )
        db.execute(
            delete(PushSubscription).where(
                PushSubscription.user_id == user_id, PushSubscription.id.not_in(newest)
            )
        )
    db.commit()
    return PushSettings(reminder=data.reminder, partner=data.partner)


def _send_one(device: PushSubscription, message: str, ttl: int) -> bool:
    """더는 쓸 수 없는 기기면 False."""
    origin = get_settings().app_origin
    try:
        webpush(
            {"endpoint": device.endpoint, "keys": {"p256dh": device.p256dh, "auth": device.auth}},
            message,
            vapid_private_key=_private_key(),
            # 알림 서버가 문제를 알릴 때 쓰는 연락처. 개인 이메일 대신 서비스 주소를 적는다.
            vapid_claims={"sub": origin if origin.startswith("https://") else "https://localhost"},
            ttl=ttl,
            timeout=TIMEOUT,
        )
    except WebPushException as error:
        status = error.response.status_code if error.response is not None else None
        if status in (404, 410):  # 앱을 지웠거나 알림을 껐다.
            return False
        logger.warning("알림 전송 실패: %s", status)
    except Exception as error:
        # 주소와 키가 로그에 남지 않게 종류만 적는다.
        logger.warning("알림 전송 실패: %s", type(error).__name__)
    return True


def _send(
    db: Session, devices: Sequence[PushSubscription], title: str, body: str, url: str, ttl: int
) -> None:
    if not devices:
        return
    message = json.dumps({"title": title, "body": body, "url": url}, ensure_ascii=False)
    with ThreadPoolExecutor(max_workers=10) as pool:
        alive = list(pool.map(lambda device: _send_one(device, message, ttl), devices))
    gone = [device.id for device, ok in zip(devices, alive, strict=True) if not ok]
    if gone:
        db.execute(delete(PushSubscription).where(PushSubscription.id.in_(gone)))
        db.commit()


def notify_partner(db: Session, author_id: int, entry_id: UUID) -> None:
    """상대에게 새 기록을 알린다. 일기는 이미 저장됐으므로 실패해도 에러를 내지 않는다."""
    if _private_key() is None:
        return
    try:
        mine = select(CoupleMember.couple_id).where(CoupleMember.user_id == author_id)
        devices = db.scalars(
            select(PushSubscription)
            .join(CoupleMember, CoupleMember.user_id == PushSubscription.user_id)
            .where(
                CoupleMember.couple_id == mine.scalar_subquery(),
                CoupleMember.user_id != author_id,
                PushSubscription.partner,
            )
        ).all()
        db.commit()  # 보내는 동안 DB 연결을 붙잡지 않는다.
        _send(
            db, devices, "새 기록이 도착했어요", "상대가 일기를 남겼어요.", f"/entry/{entry_id}", 86400
        )
    except Exception as error:
        db.rollback()
        logger.warning("새 기록 알림 실패: %s", type(error).__name__)


def send_reminders(db: Session) -> int:
    """오늘 날짜로 쓴 일기가 없는 사람에게 알린다. 알린 기기 수를 돌려준다."""
    if _private_key() is None:
        return 0
    today = datetime.now(UTC).astimezone(KST).date()
    wrote = exists().where(
        Entry.couple_id == CoupleMember.couple_id,
        Entry.author_id == PushSubscription.user_id,
        Entry.entry_date == today,
    )
    # 보내기 전에 표시해 두어 작업이 겹쳐도 같은 알림이 두 번 가지 않는다.
    devices = db.scalars(
        update(PushSubscription)
        .where(
            PushSubscription.reminder,
            CoupleMember.user_id == PushSubscription.user_id,
            or_(PushSubscription.reminded_on.is_(None), PushSubscription.reminded_on < today),
            ~wrote,
        )
        .values(reminded_on=today)
        .returning(PushSubscription)
        .execution_options(synchronize_session=False)
    ).all()
    db.commit()
    # 늦은 밤이나 다음 날 뒤늦게 울리지 않게 3시간이 지나면 버린다.
    _send(db, devices, "오늘 하루는 어땠어요?", "아직 오늘 기록이 없어요.", "/write", 3 * 3600)
    return len(devices)
