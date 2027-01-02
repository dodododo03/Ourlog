import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import frontend
from app.config import get_settings
from app.errors import register_error_handlers
from app.routers import auth, couple, entries, push
from app.security import (
    BodyLimitMiddleware,
    LocalhostRedirectMiddleware,
    OriginCheckMiddleware,
)


class HideQueryString(logging.Filter):
    """검색어도 일기 내용의 일부이므로 접근 로그에서 ? 뒤를 지운다."""

    def filter(self, record: logging.LogRecord) -> bool:
        # uvicorn.access의 args: (주소, 메서드, 경로, HTTP 버전, 상태 코드)
        if isinstance(record.args, tuple) and len(record.args) == 5:
            args = list(record.args)
            args[2] = str(args[2]).split("?", 1)[0]
            record.args = tuple(args)
        return True


logging.getLogger("uvicorn.access").addFilter(HideQueryString())

settings = get_settings()
app = FastAPI(title="Diary API")
register_error_handlers(app)

# 나중에 추가한 미들웨어가 바깥쪽이다. CORS가 바깥에 있어야 403 응답도 프론트가 읽을 수 있다.
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(OriginCheckMiddleware, allowed_origins=settings.allowed_origins)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After"],
)

app.add_middleware(LocalhostRedirectMiddleware, app_origin=settings.app_origin)

app.include_router(auth.router)
app.include_router(couple.router)
app.include_router(entries.router)
app.include_router(entries.archive_router)
app.include_router(entries.backup_router)
app.include_router(push.router)
app.include_router(push.cron_router)

frontend.install(app)
