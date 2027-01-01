import logging

import pytest
from sqlalchemy import text

from app import rate_limit
from app.database import SessionLocal
from app.main import HideQueryString
from tests.helpers import code, run_together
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


@pytest.fixture
def limiter():
    return rate_limit.RateLimiter("test", limit=5, window=60)


def try_hit(limiter, key="a") -> bool:
    with SessionLocal() as db:
        try:
            limiter.hit(db, key)
        except rate_limit.AppError:
            return False
        return True


def test_rate_limit_is_exact_under_concurrency(limiter):
    assert sum(run_together([lambda: try_hit(limiter)] * 20)) == 5
    assert try_hit(limiter, "b")  # 다른 사람의 횟수에는 영향이 없다.


def test_rate_limit_window_slides(limiter, db):
    for _ in range(5):
        assert try_hit(limiter)
    assert not try_hit(limiter)
    # 가장 오래된 시도 하나만 1분이 지났다.
    db.execute(text("UPDATE rate_limits SET hits[1] = hits[1] - interval '61 seconds'"))
    db.commit()
    assert try_hit(limiter)
    assert not try_hit(limiter)


def test_old_rate_limits_are_cleaned(limiter, db, monkeypatch):
    try_hit(limiter, "old")
    db.execute(text("UPDATE rate_limits SET expires_at = now() - interval '1 second'"))
    db.commit()
    monkeypatch.setattr(rate_limit.random, "random", lambda: 0.0)
    try_hit(limiter, "new")
    assert db.scalar(text("SELECT count(*) FROM rate_limits")) == 1


def test_rate_limit_does_not_store_email_or_ip(client, db):
    client.post("/api/auth/login", json=LOGIN)
    saved = db.scalar(text("SELECT string_agg(rate_limits::text, ' ') FROM rate_limits"))
    assert LOGIN["email"] not in saved and "testclient" not in saved


def test_concurrent_logins_stop_at_the_limit(client, make_client):
    client.post("/api/auth/signup", json=USER)
    wrong = {**LOGIN, "password": "wrong-password"}
    clients = [make_client() for _ in range(8)]
    statuses = run_together(
        [lambda c=c: c.post("/api/auth/login", json=wrong).status_code for c in clients]
    )
    assert sorted(statuses) == [401] * 5 + [429] * 3


def test_access_log_hides_query_string():
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:1", "GET", "/api/entries/search?q=비밀", "1.1", 200), None,
    )
    HideQueryString().filter(record)
    assert record.getMessage() == '127.0.0.1:1 - "GET /api/entries/search HTTP/1.1" 200'


def test_unknown_path_uses_common_error_format(client):
    response = client.get("/api/nope")
    assert (response.status_code, code(response)) == (404, "NOT_FOUND")


def test_root_redirects_to_docs(client):
    response = client.get("/", follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (307, "/docs")
