import io
import os
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest
from dotenv import dotenv_values

from tests.helpers import TEST_DB, test_db_problem

# 테스트는 데이터를 지우므로 TEST_DATABASE_URL로만 연결하고, 테스트용이 아니면 여기서 멈춘다.
# app을 import하기 전에 정해야 한다. 환경 변수가 .env보다 우선한다.
_env = {**dotenv_values(".env"), **os.environ}
TEST_URL = _env.get("TEST_DATABASE_URL") or ""
_problem = test_db_problem(
    TEST_URL, [_env.get("DATABASE_URL"), _env.get("DATABASE_URL_UNPOOLED")]
)
if _problem:
    pytest.exit(f"테스트 중단: {_problem}", returncode=3)
os.environ["DATABASE_URL"] = os.environ["DATABASE_URL_UNPOOLED"] = TEST_URL
os.environ.pop("VERCEL", None)
os.environ["PHOTO_STORAGE"] = "local"
os.environ["APP_ORIGIN"] = "https://testserver"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["COOKIE_SECURE"] = "true"
os.environ["VAPID_PRIVATE_KEY"] = os.environ["CRON_SECRET"] = ""  # 알림 테스트만 직접 켠다.
# 실제 사진 폴더를 건드리지 않게 테스트마다 비우는 임시 폴더를 쓴다.
PHOTO_DIR = Path(tempfile.mkdtemp(prefix="diary-test-photos-"))
os.environ["PHOTO_DIR"] = str(PHOTO_DIR)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import frontend  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

# 주소만 믿지 않고 실제로 연결된 DB 이름도 확인한다.
with engine.connect() as _connection:
    _db_name = _connection.scalar(text("SELECT current_database()"))
if _db_name != TEST_DB:
    pytest.exit(f"테스트 중단: DB가 {TEST_DB}가 아니라 {_db_name}입니다.", returncode=3)


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    command.upgrade(Config("alembic.ini"), "head")
    yield
    engine.dispose()
    shutil.rmtree(PHOTO_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def no_built_frontend(monkeypatch, tmp_path):
    """개발 PC에 빌드한 화면이 있어도 결과가 달라지지 않게 한다."""
    monkeypatch.setattr(frontend, "DIST", tmp_path / "dist")


@pytest.fixture(autouse=True)
def clean_state(migrated_db):
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    for path in PHOTO_DIR.glob("*"):
        path.unlink()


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


def invite_token(client) -> str:
    response = client.post("/api/couple/invites")
    assert response.status_code == 201
    return response.json()["token"]


def make_couple(first, second) -> None:
    assert first.post("/api/couple", json={}).status_code == 201
    response = second.post("/api/invites/accept", json={"token": invite_token(first)})
    assert response.status_code == 200


def write(client, **fields) -> dict:
    """일기를 하나 쓰고 응답을 돌려준다."""
    body = {"request_id": str(uuid4()), "entry_date": "2026-12-25", "mood": "happy", **fields}
    response = client.post("/api/entries", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def image_bytes(fmt="JPEG", size=(80, 60), mode="RGB", color=None, **options) -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, size, color or "red").save(buffer, fmt, **options)
    return buffer.getvalue()


def upload(client, entry_id, data=None, name="photo.jpg", type_="image/jpeg"):
    return client.put(
        f"/api/entries/{entry_id}/photo", files={"file": (name, data or image_bytes(), type_)}
    )


def stored_photos() -> list[str]:
    return sorted(path.name for path in PHOTO_DIR.glob("*"))


@pytest.fixture
def couple(login_as):
    """앨리스와 밥은 한 커플이다."""
    alice, bob = login_as("alice"), login_as("bob")
    make_couple(alice, bob)
    return alice, bob


@pytest.fixture
def alice(couple):
    return couple[0]


@pytest.fixture
def bob(couple):
    return couple[1]


@pytest.fixture
def carol(login_as):
    """다른 공간을 쓰는 사람"""
    client = login_as("carol")
    assert client.post("/api/couple", json={}).status_code == 201
    return client
