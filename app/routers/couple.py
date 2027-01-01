from fastapi import APIRouter

from app import rate_limit
from app.dependencies import ClientIp, CurrentUser, DbSession
from app.schemas.couple import (
    CoupleCreate,
    CoupleResponse,
    CoupleUpdate,
    InviteCreated,
    InviteInfo,
    InviteToken,
)
from app.services import couple as couple_service

router = APIRouter(prefix="/api", tags=["couple"])


@router.post("/couple", status_code=201)
def create_couple(data: CoupleCreate, user: CurrentUser, db: DbSession) -> CoupleResponse:
    return couple_service.create(db, user.id, data.started_on)


@router.get("/couple")
def get_couple(user: CurrentUser, db: DbSession) -> CoupleResponse:
    return couple_service.get(db, user.id)


@router.patch("/couple")
def update_couple(data: CoupleUpdate, user: CurrentUser, db: DbSession) -> CoupleResponse:
    return couple_service.update(db, user.id, data.started_on)


@router.delete("/couple/members/me", status_code=204)
def leave_couple(user: CurrentUser, db: DbSession) -> None:
    couple_service.leave(db, user.id)


@router.post("/couple/invites", status_code=201)
def create_invite(user: CurrentUser, db: DbSession) -> InviteCreated:
    return couple_service.create_invite(db, user.id)


# 토큰이 접근 로그에 남지 않게 주소가 아닌 본문으로 받는다. 초대받은 사람은 아직 가입 전일 수 있다.
@router.post("/invites/check")
def check_invite(data: InviteToken, ip: ClientIp, db: DbSession) -> InviteInfo:
    rate_limit.invite_by_ip.hit(db, ip)
    return couple_service.check_invite(db, data.token)


@router.post("/invites/accept")
def accept_invite(
    data: InviteToken, ip: ClientIp, user: CurrentUser, db: DbSession
) -> CoupleResponse:
    rate_limit.invite_by_ip.hit(db, ip)
    return couple_service.accept_invite(db, user.id, data.token)
