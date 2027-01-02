from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url
from sqlalchemy.exc import ArgumentError


def parse_database_url(value: str) -> URL:
    """Neon이 주는 postgresql:// 주소를 psycopg 드라이버용으로 바꾼다."""
    try:
        url = make_url(value)
    except ArgumentError:
        raise ValueError("DB 주소를 읽을 수 없습니다.") from None
    if url.get_backend_name() not in ("postgresql", "postgres"):
        raise ValueError("DB 주소는 postgresql://로 시작해야 합니다.")
    return url.set(drivername="postgresql+psycopg")


class Settings(BaseSettings):
    # hide_input_in_errors: 설정이 잘못됐을 때 비밀번호가 에러 메시지에 찍히지 않게 한다.
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    vercel: bool = False  # Vercel이 VERCEL=1을 넣어 준다.
    vercel_project_production_url: str = ""

    database_url: SecretStr  # 앱용. Neon에서는 pooled 주소
    database_url_unpooled: SecretStr | None = None  # 마이그레이션용. Neon의 direct 주소

    app_origin: str = ""
    cors_origins: str = ""  # 쉼표로 구분
    cookie_secure: bool = True

    photo_storage: Literal["local", "blob"] | None = None
    photo_dir: Path | None = None  # photo_storage가 local일 때만 쓴다.

    vapid_private_key: SecretStr | None = None  # 알림 서명 키. 없으면 알림을 보내지 않는다.
    cron_secret: SecretStr | None = None  # Vercel이 예약 작업을 부를 때 함께 보내는 비밀값

    @field_validator("vapid_private_key", "cron_secret")
    @classmethod
    def empty_is_none(cls, value: SecretStr | None) -> SecretStr | None:
        return value if value and value.get_secret_value() else None

    @field_validator("database_url", "database_url_unpooled")
    @classmethod
    def check_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            parse_database_url(value.get_secret_value())
        return value

    @field_validator("photo_dir")
    @classmethod
    def require_absolute(cls, value: Path | None) -> Path | None:
        # 상대 경로는 서버를 켠 위치에 따라 달라져 사진을 잃어버린 것처럼 보일 수 있다.
        if value is not None and not value.is_absolute():
            raise ValueError("PHOTO_DIR은 절대 경로여야 합니다.")
        return value

    @field_validator("app_origin", "cors_origins")
    @classmethod
    def check_origins(cls, value: str) -> str:
        origins = [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
        if any(not o.startswith(("http://", "https://")) for o in origins):
            raise ValueError("Origin은 http:// 또는 https://로 시작해야 합니다.")
        return ",".join(origins)

    @model_validator(mode="after")
    def fill_by_environment(self) -> Self:
        if self.photo_storage is None:
            self.photo_storage = "blob" if self.vercel else "local"
        if not self.app_origin:
            host = self.vercel_project_production_url
            self.app_origin = f"https://{host}" if self.vercel and host else "http://localhost:8000"
        if self.photo_storage == "local" and self.photo_dir is None:
            raise ValueError("PHOTO_STORAGE=local이면 PHOTO_DIR이 필요합니다.")
        if self.vercel:
            # Vercel의 폴더는 요청이 끝나면 사라질 수 있어 사진을 잃는다.
            if self.photo_storage != "blob":
                raise ValueError("Vercel에서는 PHOTO_STORAGE=blob이어야 합니다.")
            if not self.cookie_secure or not self.app_origin.startswith("https://"):
                raise ValueError("Vercel에서는 COOKIE_SECURE=true와 https 주소가 필요합니다.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o for o in self.cors_origins.split(",") if o]

    @property
    def allowed_origins(self) -> frozenset[str]:
        return frozenset([self.app_origin, *self.cors_origin_list])

    @property
    def app_db_url(self) -> URL:
        return parse_database_url(self.database_url.get_secret_value())

    @property
    def migration_db_url(self) -> URL:
        url = parse_database_url((self.database_url_unpooled or self.database_url).get_secret_value())
        if "-pooler." in (url.host or ""):
            raise ValueError("마이그레이션에는 DATABASE_URL_UNPOOLED에 direct 주소가 필요합니다.")
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
