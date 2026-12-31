import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.database import utcnow
from app.dependencies import SESSION_COOKIE
from app.models import User, UserSession
from app.security import hash_token
from app.services import auth as auth_service
from tests.helpers import code

USER = {"email": "dana@example.com", "password": "password-123", "nickname": "다나"}
LOGIN = {"email": USER["email"], "password": USER["password"]}


def test_signup_logs_in(client):
    response = client.post("/api/auth/signup", json=USER)
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "email", "nickname", "created_at"}
    assert body["nickname"] == "다나"
    assert body["created_at"].endswith("Z")
    assert client.get("/api/auth/me").json() == body


def test_signup_stores_argon2id_and_lowercase_email(client, db):
    client.post("/api/auth/signup", json={**USER, "email": "Dana@Example.COM"})
    user = db.scalar(select(User))
    assert user.email == "dana@example.com"
    assert user.password_hash.startswith("$argon2id$")


def test_email_is_case_insensitive(client, make_client):
    client.post("/api/auth/signup", json=USER)
    duplicate = make_client().post("/api/auth/signup", json={**USER, "email": "DANA@example.com"})
    assert (duplicate.status_code, code(duplicate)) == (409, "EMAIL_TAKEN")
    login = make_client().post("/api/auth/login", json={**LOGIN, "email": "DANA@example.com"})
    assert login.status_code == 200


def test_concurrent_signup_creates_one_user(make_client, db, monkeypatch):
    # 두 요청이 모두 중복 확인을 통과한 뒤 INSERT하도록 맞춰서 UNIQUE 위반을 일으킨다.
    barrier = threading.Barrier(2, timeout=10)
    original = auth_service.hash_password

    def synced_hash(password):
        result = original(password)
        barrier.wait()
        return result

    monkeypatch.setattr(auth_service, "hash_password", synced_hash)
    clients = [make_client(), make_client()]
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda c: c.post("/api/auth/signup", json=USER), clients))
    assert sorted(r.status_code for r in responses) == [201, 409]
    assert db.scalar(select(func.count()).select_from(User)) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("email", "not-an-email"),
        ("password", "1234567"),
        ("password", "a" * 129),
        ("password", None),
        ("nickname", "   "),
        ("nickname", "가" * 31),
    ],
)
def test_signup_rejects_invalid_input(client, field, value):
    response = client.post("/api/auth/signup", json={**USER, field: value})
    assert (response.status_code, code(response)) == (422, "VALIDATION_ERROR")
    assert [d["field"] for d in response.json()["error"]["details"]] == [field]


def test_boundary_lengths_and_emoji_nickname(client):
    data = {**USER, "password": "비밀번호여덟글자", "nickname": "🍲" * 30}
    response = client.post("/api/auth/signup", json=data)
    assert response.status_code == 201
    assert response.json()["nickname"] == "🍲" * 30


def test_validation_error_does_not_echo_password(client):
    response = client.post("/api/auth/signup", json={**USER, "password": "secret7"})
    assert response.status_code == 422
    assert "secret7" not in response.text


def test_login(client, make_client):
    client.post("/api/auth/signup", json=USER)
    other = make_client()
    response = other.post("/api/auth/login", json=LOGIN)
    assert response.status_code == 200
    assert other.get("/api/auth/me").json()["email"] == USER["email"]


def test_login_failure_does_not_reveal_account(client, make_client):
    client.post("/api/auth/signup", json=USER)
    wrong_password = make_client().post(
        "/api/auth/login", json={**LOGIN, "password": "wrong-password"}
    )
    no_account = make_client().post(
        "/api/auth/login", json={**LOGIN, "email": "nobody@example.com"}
    )
    assert wrong_password.status_code == no_account.status_code == 401
    assert wrong_password.json() == no_account.json()
    assert "set-cookie" not in wrong_password.headers


def test_session_cookie_and_stored_hash(client, db):
    response = client.post("/api/auth/signup", json=USER)
    cookie = response.headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=lax", "path=/", "max-age=2592000"):
        assert attribute in cookie
    token = client.cookies[SESSION_COOKIE]
    session = db.scalar(select(UserSession))
    assert session.token_hash == hash_token(token)
    assert session.token_hash != token.encode()
    assert abs(session.expires_at - utcnow() - timedelta(days=30)) < timedelta(minutes=1)


def test_logout_only_ends_current_session(client, make_client):
    client.post("/api/auth/signup", json=USER)
    other = make_client()
    other.post("/api/auth/login", json=LOGIN)
    token = client.cookies[SESSION_COOKIE]

    assert client.post("/api/auth/logout").status_code == 204
    assert SESSION_COOKIE not in client.cookies
    # 쿠키를 따로 보관해 둔 경우에도 서버에서 거부해야 한다.
    stolen = make_client()
    stolen.cookies.set(SESSION_COOKIE, token)
    assert stolen.get("/api/auth/me").status_code == 401
    assert other.get("/api/auth/me").status_code == 200


def test_logout_without_session(client):
    assert client.post("/api/auth/logout").status_code == 204


def test_expired_session_is_rejected_and_cleaned_on_login(client, make_client, db):
    client.post("/api/auth/signup", json=USER)
    db.execute(update(UserSession).values(expires_at=utcnow() - timedelta(seconds=1)))
    db.commit()
    response = client.get("/api/auth/me")
    assert (response.status_code, code(response)) == (401, "UNAUTHENTICATED")

    make_client().post("/api/auth/login", json=LOGIN)
    assert db.scalar(select(func.count()).select_from(UserSession)) == 1


def test_me_requires_valid_cookie(client):
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.set(SESSION_COOKIE, "forged-token")
    assert client.get("/api/auth/me").status_code == 401


def test_update_nickname(client, make_client):
    assert client.patch("/api/auth/me", json={"nickname": "새이름"}).status_code == 401
    client.post("/api/auth/signup", json=USER)
    response = client.patch("/api/auth/me", json={"nickname": "  새이름 💛 "})
    assert (response.status_code, response.json()["nickname"]) == (200, "새이름 💛")
    assert client.get("/api/auth/me").json()["nickname"] == "새이름 💛"


@pytest.mark.parametrize("nickname", ["", "   ", "가" * 31, None])
def test_update_nickname_rejects_invalid(client, nickname):
    client.post("/api/auth/signup", json=USER)
    assert client.patch("/api/auth/me", json={"nickname": nickname}).status_code == 422
