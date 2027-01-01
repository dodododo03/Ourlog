import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.security import LocalhostRedirectMiddleware


def open_at(base_url, path, app_origin="http://localhost:8000", method="GET"):
    app = FastAPI()
    app.add_middleware(LocalhostRedirectMiddleware, app_origin=app_origin)

    @app.api_route("/{path:path}", methods=["GET", "POST"])
    def page(path: str) -> str:
        return path

    return TestClient(app, base_url=base_url).request(method, path, follow_redirects=False)


@pytest.mark.parametrize("path", ["/", "/docs", "/login?next=%2Finvite", "/%EC%9D%BC%EA%B8%B0"])
def test_loopback_ip_moves_to_localhost(path):
    response = open_at("http://127.0.0.1:8000", path)
    assert response.status_code == 307
    assert response.headers["location"] == f"http://localhost:8000{path}"


def test_other_requests_are_left_alone():
    assert open_at("http://localhost:8000", "/").status_code == 200
    assert open_at("http://127.0.0.1:9000", "/").status_code == 200
    assert open_at("http://127.0.0.1:8000", "/api/auth/me").status_code == 200
    assert open_at("http://127.0.0.1:8000", "/login", method="POST").status_code == 200


def test_production_never_redirects():
    response = open_at("http://127.0.0.1:8000", "/", app_origin="https://ourlog.example")
    assert response.status_code == 200
