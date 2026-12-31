from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import utcnow
from app.errors import AppError
from app.models import Couple, CoupleInvite, CoupleMember, User
from app.schemas.couple import CoupleResponse, InviteCreated, InviteInfo, Member
from app.security import hash_token, new_token

INVITE_LIFETIME = timedelta(days=7)
MAX_MEMBERS = 2


def _no_couple(status: int = 404) -> AppError:
    return AppError(status, "NO_COUPLE", "아직 커플 공간이 없습니다.")


def _already_in_couple() -> AppError:
    return AppError(409, "ALREADY_IN_COUPLE", "이미 커플 공간에 속해 있습니다.")


def _couple_full() -> AppError:
    return AppError(409, "COUPLE_FULL", "이미 두 사람이 함께하는 공간입니다.")


def _invite_invalid() -> AppError:
    # 만료, 사용됨, 없음을 구분해 주지 않는다.
    return AppError(410, "INVITE_INVALID", "만료되었거나 이미 사용된 초대입니다.")


def find_couple_id(db: Session, user_id: int) -> int | None:
    return db.scalar(select(CoupleMember.couple_id).where(CoupleMember.user_id == user_id))


def require_couple_id(db: Session, user_id: int, status: int = 403) -> int:
    couple_id = find_couple_id(db, user_id)
    if couple_id is None:
        raise _no_couple(status)
    return couple_id


def _lock(db: Session, couple_id: int) -> Couple:
    return db.scalar(
        select(Couple)
        .where(Couple.id == couple_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


@contextmanager
def transaction(db: Session) -> Iterator[None]:
    """끝나면 커밋하고, 에러가 나면 응답을 보내기 전에 바로 롤백해 잠금을 푼다."""
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


@contextmanager
def locked_couple(db: Session, user_id: int, missing_status: int = 403) -> Iterator[int]:
    """내 공간을 잠그고 쓰기 작업을 한다.

    공간과 일기의 모든 쓰기가 couples 행을 먼저 잠그므로 한 공간의 쓰기는 차례대로 처리된다.
    잠그는 순서가 항상 같아 교착이 없고, 상대가 나가는 중에 일기가 저장되는 일도 없다.
    """
    with transaction(db):
        couple_id = require_couple_id(db, user_id, missing_status)
        _lock(db, couple_id)
        # 잠금을 기다리는 동안 공간이 닫혔을 수 있다.
        if find_couple_id(db, user_id) != couple_id:
            raise _no_couple(missing_status)
        yield couple_id


def _to_response(db: Session, couple_id: int, user_id: int) -> CoupleResponse:
    started_on = db.scalar(select(Couple.started_on).where(Couple.id == couple_id))
    members = db.execute(
        select(User.id, User.nickname)
        .join(CoupleMember, CoupleMember.user_id == User.id)
        .where(CoupleMember.couple_id == couple_id)
        .order_by(CoupleMember.slot)
    )
    return CoupleResponse(
        started_on=started_on,
        members=[Member(nickname=nickname, is_me=id_ == user_id) for id_, nickname in members],
    )


def get(db: Session, user_id: int) -> CoupleResponse:
    return _to_response(db, require_couple_id(db, user_id, 404), user_id)


def _add_member(db: Session, couple_id: int, user_id: int, slot: int) -> None:
    db.add(CoupleMember(user_id=user_id, couple_id=couple_id, slot=slot))
    try:
        db.flush()
    except IntegrityError:
        # 같은 사람이 동시에 두 공간에 들어가려 한 경우. 기본 키가 막는다.
        raise _already_in_couple() from None


def create(db: Session, user_id: int, started_on: date | None) -> CoupleResponse:
    with transaction(db):
        if find_couple_id(db, user_id) is not None:
            raise _already_in_couple()
        couple = Couple(started_on=started_on)
        db.add(couple)
        db.flush()
        _add_member(db, couple.id, user_id, slot=1)
        return _to_response(db, couple.id, user_id)


def update(db: Session, user_id: int, started_on: date | None) -> CoupleResponse:
    with locked_couple(db, user_id, missing_status=404) as couple_id:
        db.get(Couple, couple_id).started_on = started_on
        db.flush()
        return _to_response(db, couple_id, user_id)


def _member_slots(db: Session, couple_id: int) -> set[int]:
    return set(db.scalars(select(CoupleMember.slot).where(CoupleMember.couple_id == couple_id)))


def create_invite(db: Session, user_id: int) -> InviteCreated:
    with locked_couple(db, user_id, missing_status=404) as couple_id:
        if len(_member_slots(db, couple_id)) >= MAX_MEMBERS:
            raise _couple_full()
        # 링크를 잘못 보냈을 때 새로 만들면 이전 링크가 무효가 된다.
        db.execute(
            delete(CoupleInvite).where(
                CoupleInvite.couple_id == couple_id, CoupleInvite.used_at.is_(None)
            )
        )
        token = new_token()
        expires_at = utcnow() + INVITE_LIFETIME
        db.add(
            CoupleInvite(
                couple_id=couple_id,
                created_by=user_id,
                token_hash=hash_token(token),
                expires_at=expires_at,
            )
        )
        return InviteCreated(token=token, expires_at=expires_at)


def check_invite(db: Session, token: str) -> InviteInfo:
    row = db.execute(
        select(User.nickname, CoupleInvite.expires_at)
        .join(User, User.id == CoupleInvite.created_by)
        .where(
            CoupleInvite.token_hash == hash_token(token),
            CoupleInvite.used_at.is_(None),
            CoupleInvite.expires_at > utcnow(),
        )
    ).one_or_none()
    if row is None:
        raise _invite_invalid()
    return InviteInfo(inviter_nickname=row.nickname, expires_at=row.expires_at)


def accept_invite(db: Session, user_id: int, token: str) -> CoupleResponse:
    find_invite = (
        select(CoupleInvite)
        .where(CoupleInvite.token_hash == hash_token(token))
        .execution_options(populate_existing=True)
    )
    with transaction(db):
        invite = db.scalar(find_invite)
        if invite is None:
            raise _invite_invalid()
        couple_id = invite.couple_id
        couple = _lock(db, couple_id)
        # 잠금을 기다리는 동안 다른 사람이 수락했을 수 있으니 다시 읽는다.
        invite = db.scalar(find_invite)
        if invite is None or couple.ended_at is not None:
            raise _invite_invalid()
        my_couple_id = find_couple_id(db, user_id)
        if invite.used_by == user_id and my_couple_id == couple_id:
            return _to_response(db, couple_id, user_id)  # 응답을 못 받아 다시 보낸 요청
        if invite.used_at is not None or invite.expires_at <= utcnow():
            raise _invite_invalid()
        if my_couple_id is not None:
            raise _already_in_couple()
        free = {1, 2} - _member_slots(db, couple_id)
        if not free:
            raise _couple_full()
        _add_member(db, couple_id, user_id, slot=min(free))
        invite.used_by = user_id
        invite.used_at = utcnow()
        db.flush()
        return _to_response(db, couple_id, user_id)


def leave(db: Session, user_id: int) -> None:
    """한 명이 나가면 공간을 닫는다. 일기는 지우지 않고 각자의 보관함에서만 보인다."""
    with locked_couple(db, user_id, missing_status=404) as couple_id:
        db.get(Couple, couple_id).ended_at = utcnow()
        db.execute(delete(CoupleMember).where(CoupleMember.couple_id == couple_id))
        db.execute(delete(CoupleInvite).where(CoupleInvite.couple_id == couple_id))
