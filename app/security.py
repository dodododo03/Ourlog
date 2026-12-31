import hashlib
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
from starlette.types import ASGIApp, Receive, Scope, Send

from app.errors import error_response

# OWASP 권장 최소 설정. 해시 한 번에 19MiB를 쓰므로 메모리가 작은 서버에서도 버틴다.
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, type=Type.ID)
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """사용자가 없으면(None) 가짜 해시를 검증해 응답 시간으로 가입 여부를 알 수 없게 한다."""
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except VerifyMismatchError:
        return False
    return password_hash is not None


def new_session_token() -> str:
    return secrets.token_urlsafe(32)  # 256비트


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


class OriginCheckMiddleware:
    """상태를 바꾸는 요청은 허용된 Origin에서 온 것만 받는다(CSRF 방어)."""

    SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

    def __init__(self, app: ASGIApp, allowed_origins: frozenset[str]):
        self.app = app
        self.allowed_origins = allowed_origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] not in self.SAFE_METHODS:
            origin = dict(scope["headers"]).get(b"origin", b"").decode("latin-1")
            if origin not in self.allowed_origins:
                response = error_response(
                    403, "ORIGIN_NOT_ALLOWED", "허용되지 않은 출처의 요청입니다."
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
