import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException


logger = logging.getLogger("uvicorn.error")


class AppError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        headers: dict[str, str] | None = None,
        extra: dict | None = None,
    ):
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers
        self.extra = extra  # 응답 본문에서 error 옆에 붙일 값


def error_response(
    status: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
    details: list[dict] | None = None,
    extra: dict | None = None,
) -> JSONResponse:
    error: dict = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return JSONResponse({"error": error, **(extra or {})}, status_code=status, headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.message, exc.headers, extra=exc.extra)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # 기본 응답에 들어가는 input에는 비밀번호나 일기 본문이 있을 수 있어 뺀다.
        details = [
            {
                "field": ".".join(str(part) for part in err["loc"][1:]),
                "type": err["type"],
                "message": err["msg"],
            }
            for err in exc.errors()
        ]
        return error_response(
            422, "VALIDATION_ERROR", "입력값을 확인해 주세요.", details=details
        )

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        codes = {400: "BAD_REQUEST", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
        messages = {404: "없는 주소입니다.", 405: "허용되지 않은 메서드입니다."}
        return error_response(
            exc.status_code,
            codes.get(exc.status_code, "HTTP_ERROR"),
            messages.get(exc.status_code, "요청을 처리할 수 없습니다."),
            exc.headers,
        )

    async def handle_db_unavailable(request: Request, exc: Exception) -> JSONResponse:
        # 쉬던 DB가 깨어나는 중이거나 연결이 끊긴 경우. 자세한 내용은 주소가 섞일 수 있어 종류만 남긴다.
        logger.warning("DB 연결 실패: %s", type(exc).__name__)
        return error_response(
            503,
            "DB_UNAVAILABLE",
            "서버가 잠에서 깨는 중이에요. 잠시 후 다시 시도해 주세요.",
            {"Retry-After": "3"},
        )

    for error in (OperationalError, InterfaceError, PoolTimeoutError):
        app.add_exception_handler(error, handle_db_unavailable)

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        return error_response(500, "INTERNAL_ERROR", "서버 오류가 발생했습니다.")
