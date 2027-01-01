from typing import Annotated

from fastapi import Cookie, Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.errors import AppError
from app.models import User
from app.services import auth as auth_service

SESSION_COOKIE = "diary_session"

DbSession = Annotated[Session, Depends(get_db)]
SessionToken = Annotated[str | None, Cookie(alias=SESSION_COOKIE, include_in_schema=False)]


def _client_ip(request: Request) -> str:
    if get_settings().vercel:
        # Vercel이 직접 채우는 헤더라 사용자가 꾸며 보낼 수 없다.
        return request.headers.get("x-vercel-forwarded-for", "unknown").split(",")[0].strip()
    return request.client.host if request.client else "unknown"


ClientIp = Annotated[str, Depends(_client_ip)]


def get_current_user(db: DbSession, token: SessionToken = None) -> User:
    user = auth_service.find_user_by_token(db, token) if token else None
    if user is None:
        raise AppError(401, "UNAUTHENTICATED", "로그인이 필요합니다.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
