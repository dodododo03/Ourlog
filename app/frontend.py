import mimetypes
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send

# 빌드한 화면. 없으면 API만 동작한다.
DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

# Windows는 레지스트리 값에 따라 .js를 text/plain으로 보내기도 해서 직접 정한다.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/manifest+json", ".webmanifest")


def install(app: FastAPI) -> None:
    """어떤 API 주소와도 맞지 않는 요청에만 화면을 보여준다.

    "/" 전체를 mount하면 메서드가 틀린 API 요청(405)까지 화면이 가로채므로 쓰지 않는다.
    """
    api_not_found = app.router.default

    async def serve(scope: Scope, receive: Receive, send: Send) -> None:
        path = scope["path"]
        if (
            scope["type"] != "http"
            or scope["method"] not in ("GET", "HEAD")
            or path == "/api"
            or path.startswith("/api/")
        ):
            return await api_not_found(scope, receive, send)
        if not (DIST / "index.html").is_file():
            if path == "/":
                return await RedirectResponse("/docs")(scope, receive, send)
            return await api_not_found(scope, receive, send)

        # 확장자가 없으면 /calendar 같은 화면 주소이므로 index.html을 준다.
        is_page = "." not in path.rsplit("/", 1)[-1]
        name = "index.html" if is_page else path.lstrip("/")
        try:
            response = await StaticFiles(directory=DIST).get_response(name, scope)
        except HTTPException:
            return await api_not_found(scope, receive, send)
        # assets/ 안의 파일은 내용이 바뀌면 이름도 바뀐다.
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if path.startswith("/assets/") else "no-cache"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        await response(scope, receive, send)

    app.router.default = serve
