import pytest
from pydantic import ValidationError

from app.config import Settings
from tests.helpers import test_db_problem as db_problem

NEON = "postgresql://owner:hunter2-secret@ep-a-1-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require"
DIRECT = NEON.replace("-pooler", "")


@pytest.fixture
def make(monkeypatch):
    for name in (
        "DATABASE_URL", "DATABASE_URL_UNPOOLED", "APP_ORIGIN", "CORS_ORIGINS",
        "COOKIE_SECURE", "PHOTO_STORAGE", "PHOTO_DIR", "VERCEL",
    ):
        monkeypatch.delenv(name, raising=False)
    return lambda **values: Settings(_env_file=None, **{"database_url": NEON, **values})


VERCEL = {"vercel": True, "vercel_project_production_url": "ourlog.vercel.app"}


def test_app_uses_pooled_and_migrations_use_direct(make):
    settings = make(**VERCEL, database_url_unpooled=DIRECT)
    assert settings.app_db_url.drivername == "postgresql+psycopg"
    assert "-pooler." in settings.app_db_url.host
    assert "-pooler." not in settings.migration_db_url.host
    with pytest.raises(ValueError) as error:
        _ = make(**VERCEL).migration_db_url
    assert "hunter2" not in str(error.value)


def test_vercel_defaults(make):
    settings = make(**VERCEL)
    assert settings.photo_storage == "blob"
    assert settings.allowed_origins == {"https://ourlog.vercel.app"}


@pytest.mark.parametrize(
    "values",
    [
        {**VERCEL, "photo_storage": "local", "photo_dir": "C:/x"},
        {**VERCEL, "cookie_secure": False},
        {**VERCEL, "app_origin": "http://localhost:8000"},
        {"photo_storage": "local"},
        {"photo_dir": "photos"},
        {"photo_dir": "C:/x", "database_url": "mysql://u:hunter2-secret@localhost/diary"},
        {"photo_dir": "C:/x", "database_url": "hunter2-secret"},
    ],
)
def test_wrong_settings_stop_the_server_without_leaking(make, values):
    with pytest.raises(ValidationError) as error:
        make(**values)
    assert "hunter2" not in str(error.value)


@pytest.mark.parametrize(
    ("test_url", "safe"),
    [
        ("", False),
        (NEON, False),
        ("postgresql://u:p@localhost/diary_test", False),
        ("postgresql://u:p@real-pooler.neon.tech/ourlog_test", False),
        ("postgresql://u:p@localhost/ourlog_test", True),
    ],
)
def test_tests_refuse_other_databases(test_url, safe):
    real = [NEON, "postgresql://u:p@real.neon.tech/ourlog_test", None]
    assert (db_problem(test_url, real) is None) == safe
