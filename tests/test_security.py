import logging

import pytest
from pydantic import ValidationError

from app import rate_limit
from app.config import Settings
from app.main import HideQueryString
from tests.helpers import code
from tests.test_auth import LOGIN, USER


@pytest.mark.parametrize(
    "origin", [None, "null", "https://evil.example", "https://testserver.evil.example"]
)
@pytest.mark.parametrize("path", ["signup", "login", "logout"])
def test_unknown_origin_is_blocked(client, origin, path):
    del client.headers["Origin"]
    headers = {"Origin": origin} if origin else {}
    response = client.post(f"/api/auth/{path}", json=USER, headers=headers)
    assert (response.status_code, code(response)) == (403, "ORIGIN_NOT_ALLOWED")


def test_get_does_not_need_origin(client):
    client.post("/api/auth/signup", json=USER)
    del client.headers["Origin"]
    assert client.get("/api/auth/me").status_code == 200


def test_cors_allows_only_configured_origin(client):
    preflight = {"Access-Control-Request-Method": "POST"}
    allowed = client.options(
        "/api/auth/login", headers={**preflight, "Origin": "http://localhost:5173"}
    )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert allowed.headers["access-control-allow-credentials"] == "true"
    denied = client.options(
        "/api/auth/login", headers={**preflight, "Origin": "https://evil.example"}
    )
    assert "access-control-allow-origin" not in denied.headers


def test_login_rate_limit_per_email(client):
    client.post("/api/auth/signup", json=USER)
    wrong = {**LOGIN, "password": "wrong-password"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=wrong).status_code == 401
    # 한도를 넘으면 맞는 비밀번호도 막힌다.
    blocked = client.post("/api/auth/login", json=LOGIN)
    assert (blocked.status_code, code(blocked)) == (429, "RATE_LIMITED")
    assert 1 <= int(blocked.headers["retry-after"]) <= 300
    # 같은 IP의 다른 이메일은 아직 시도할 수 있다.
    other = client.post("/api/auth/login", json={**wrong, "email": "other@example.com"})
    assert other.status_code == 401


def test_successful_login_resets_email_limit(client):
    client.post("/api/auth/signup", json=USER)
    wrong = {**LOGIN, "password": "wrong-password"}
    for _ in range(2):
        for _ in range(4):
            assert client.post("/api/auth/login", json=wrong).status_code == 401
        assert client.post("/api/auth/login", json=LOGIN).status_code == 200


def test_login_rate_limit_per_ip(client):
    statuses = [
        client.post(
            "/api/auth/login", json={"email": f"u{i}@example.com", "password": "x"}
        ).status_code
        for i in range(21)
    ]
    assert statuses == [401] * 20 + [429]


def test_signup_rate_limit(client):
    statuses = [
        client.post(
            "/api/auth/signup", json={**USER, "email": f"u{i}@example.com"}
        ).status_code
        for i in range(6)
    ]
    assert statuses == [201] * 5 + [429]


def test_rate_limit_window_expires(monkeypatch):
    now = 1000.0
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now)
    limiter = rate_limit.RateLimiter(limit=1, window=60)
    limiter.hit("a")
    with pytest.raises(rate_limit.AppError):
        limiter.hit("a")
    now += 61
    limiter.hit("a")


def test_access_log_hides_query_string():
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:1", "GET", "/api/entries/search?q=비밀", "1.1", 200), None,
    )
    HideQueryString().filter(record)
    assert record.getMessage() == '127.0.0.1:1 - "GET /api/entries/search HTTP/1.1" 200'


def test_root_db_user_is_rejected():
    with pytest.raises(ValidationError) as error:
        Settings(db_user="root", db_password="hunter2-secret", db_name="diary", photo_dir="C:/x")
    assert "hunter2-secret" not in str(error.value)


def test_photo_dir_must_be_absolute():
    with pytest.raises(ValidationError):
        Settings(db_user="u", db_password="p", db_name="diary", photo_dir="photos")


def test_unknown_path_uses_common_error_format(client):
    response = client.get("/api/nope")
    assert (response.status_code, code(response)) == (404, "NOT_FOUND")


def test_root_redirects_to_docs(client):
    response = client.get("/", follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (307, "/docs")
