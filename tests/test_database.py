import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

from app import database
from app.routers import auth
from tests.helpers import code
from tests.test_auth import LOGIN, USER


def test_connection_closed_by_server_is_replaced(client):
    """Neon이 잠들면서 연결을 끊은 상황"""
    client.post("/api/auth/signup", json=USER)
    with database.engine.connect() as admin:
        admin.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = current_database() AND pid <> pg_backend_pid()"
            )
        )
    assert client.get("/api/auth/me").status_code == 200


def test_first_connection_is_retried(monkeypatch):
    monkeypatch.setattr(database.time, "sleep", lambda _: None)
    calls = []

    class Dialect:
        def connect(self):
            calls.append(1)
            if len(calls) == 1:
                raise psycopg.OperationalError("waking up")
            return "connection"

    assert database.connect_with_retry(Dialect(), None, (), {}) == "connection"
    assert len(calls) == 2


def test_db_outage_is_a_clear_503(client, monkeypatch):
    def fail(*args):
        raise OperationalError("SELECT secret", {}, Exception("password=hunter2"))

    monkeypatch.setattr(auth.auth_service, "login", fail)
    response = client.post("/api/auth/login", json=LOGIN)
    assert (response.status_code, code(response)) == (503, "DB_UNAVAILABLE")
    assert "hunter2" not in response.text


def test_email_is_case_insensitive(client, db):
    assert client.post("/api/auth/signup", json=USER).status_code == 201
    upper = {**USER, "email": USER["email"].upper()}
    assert code(client.post("/api/auth/signup", json=upper)) == "EMAIL_TAKEN"
    assert client.post("/api/auth/login", json={**LOGIN, "email": upper["email"]}).status_code == 200
    # 앱을 거치지 않고 대문자를 넣어도 DB가 거부한다.
    with pytest.raises(IntegrityError):
        db.execute(text("UPDATE users SET email = upper(email)"))


@pytest.mark.parametrize("field", ["title", "content"])
def test_nul_character_is_rejected(alice, field):
    body = {
        "request_id": "11111111-1111-4111-8111-111111111111",
        "entry_date": "2026-12-25", "mood": "happy", field: "a\x00b",
    }
    assert alice.post("/api/entries", json=body).status_code == 422


def test_client_ip_on_vercel(monkeypatch):
    from starlette.requests import Request

    from app import dependencies

    request = Request(
        {
            "type": "http", "client": ("10.0.0.1", 1),
            "headers": [(b"x-vercel-forwarded-for", b"203.0.113.7"), (b"x-forwarded-for", b"1.1.1.1")],
        }
    )
    assert dependencies._client_ip(request) == "10.0.0.1"  # 로컬에서는 헤더를 믿지 않는다.
    monkeypatch.setattr(dependencies.get_settings(), "vercel", True)
    assert dependencies._client_ip(request) == "203.0.113.7"
