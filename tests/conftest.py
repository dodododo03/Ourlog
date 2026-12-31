import os

import pytest

TEST_DB = "diary_test"

# app을 import하기 전에 정해야 한다. 환경 변수가 .env보다 우선한다.
os.environ["DB_NAME"] = os.environ.get("TEST_DB_NAME", TEST_DB)
os.environ["APP_ORIGIN"] = "https://testserver"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["COOKIE_SECURE"] = "true"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import rate_limit  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

# 테스트는 데이터를 지우므로, 실제로 연결된 DB가 diary_test가 아니면 여기서 멈춘다.
with engine.connect() as _connection:
    _db_name = _connection.scalar(text("SELECT DATABASE()"))
if _db_name != TEST_DB:
    pytest.exit(f"테스트 중단: DB가 {TEST_DB}가 아니라 {_db_name}입니다.", returncode=3)


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    command.upgrade(Config("alembic.ini"), "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_state(migrated_db):
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    for limiter in (
        rate_limit.login_by_ip,
        rate_limit.login_by_ip_email,
        rate_limit.signup_by_ip,
    ):
        limiter.clear()


@pytest.fixture
def make_client():
    """기기(브라우저) 하나에 해당하는 클라이언트를 만든다. 쿠키는 서로 섞이지 않는다."""

    def _make() -> TestClient:
        # https여야 Secure 쿠키가 다시 전송된다.
        return TestClient(
            app, base_url="https://testserver", headers={"Origin": "https://testserver"}
        )

    return _make


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def login_as(make_client):
    """새 사용자로 가입해 로그인된 클라이언트를 돌려준다."""

    def _login(name: str) -> TestClient:
        client = make_client()
        response = client.post(
            "/api/auth/signup",
            json={"email": f"{name}@example.com", "password": "password-123", "nickname": name},
        )
        assert response.status_code == 201
        return client

    return _login


@pytest.fixture
def alice(login_as):
    return login_as("alice")


@pytest.fixture
def bob(login_as):
    return login_as("bob")
