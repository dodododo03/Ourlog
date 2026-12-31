import hashlib
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
from starlette.types import ASGIApp, Message, Receive, Scope, Send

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


def new_token() -> str:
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


class BodyLimitMiddleware:
    """너무 큰 요청을 다 읽기 전에 413으로 끊는다."""

    JSON_LIMIT = 256 * 1024
    PHOTO_LIMIT = 10 * 1024 * 1024 + 64 * 1024  # 사진 10MB + multipart 구분자

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        is_photo = scope["path"].endswith("/photo")
        limit = self.PHOTO_LIMIT if is_photo else self.JSON_LIMIT
        too_large = (
            error_response(413, "PHOTO_TOO_LARGE", "사진은 10MB까지 올릴 수 있습니다.")
            if is_photo
            else error_response(413, "BODY_TOO_LARGE", "요청이 너무 큽니다.")
        )
        declared = dict(scope["headers"]).get(b"content-length", b"0")
        if declared.isdigit() and int(declared) > limit:
            await too_large(scope, receive, send)
            return

        # 길이를 알리지 않고 나눠 보내는 요청은 읽으면서 센다.
        received = 0
        started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            return {"type": "http.disconnect"} if received > limit else message

        async def limited_send(message: Message) -> None:
            nonlocal started
            if received > limit and not started:
                return  # 앱이 만든 응답 대신 아래에서 413을 보낸다.
            started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, limited_send)
        except Exception:
            if received <= limit or started:
                raise
        if received > limit and not started:
            await too_large(scope, receive, send)
