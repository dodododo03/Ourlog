from fastapi import APIRouter, Response

from app import rate_limit
from app.config import get_settings
from app.dependencies import SESSION_COOKIE, ClientIp, CurrentUser, DbSession, SessionToken
from app.models import User
from app.schemas.auth import LoginRequest, ProfileUpdate, SignupRequest, UserResponse
from app.services import auth as auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _cookie_options() -> dict:
    # 지울 때도 속성이 같아야 브라우저가 같은 쿠키로 본다.
    return {
        "path": "/",
        "httponly": True,
        "secure": get_settings().cookie_secure,
        "samesite": "lax",
    }


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(auth_service.SESSION_LIFETIME.total_seconds()),
        **_cookie_options(),
    )


@router.post("/signup", status_code=201, response_model=UserResponse)
def signup(data: SignupRequest, ip: ClientIp, response: Response, db: DbSession) -> User:
    rate_limit.signup_by_ip.hit(db, ip)
    user, token = auth_service.signup(db, data)
    _set_session_cookie(response, token)
    return user


@router.post("/login", response_model=UserResponse)
def login(data: LoginRequest, ip: ClientIp, response: Response, db: DbSession) -> User:
    key = f"{ip}|{data.email}"
    rate_limit.login_by_ip.hit(db, ip)
    rate_limit.login_by_ip_email.hit(db, key)
    user, token = auth_service.login(db, data)
    rate_limit.login_by_ip_email.reset(db, key)
    _set_session_cookie(response, token)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response, db: DbSession, token: SessionToken = None) -> None:
    if token:
        auth_service.logout(db, token)
    response.delete_cookie(SESSION_COOKIE, **_cookie_options())


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserResponse)
def update_me(data: ProfileUpdate, user: CurrentUser, db: DbSession) -> User:
    return auth_service.update_profile(db, user, data)
