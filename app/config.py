from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    # hide_input_in_errors: 설정이 잘못됐을 때 비밀번호가 에러 메시지에 찍히지 않게 한다.
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str
    db_password: SecretStr
    db_name: str

    app_origin: str = "http://localhost:8000"
    cors_origins: str = ""  # 쉼표로 구분
    cookie_secure: bool = True
    photo_dir: Path

    @field_validator("db_user")
    @classmethod
    def reject_root(cls, value: str) -> str:
        if value.strip().lower() == "root":
            raise ValueError("앱에서 root 계정을 쓸 수 없습니다. 전용 계정을 만들어 주세요.")
        return value

    @field_validator("photo_dir")
    @classmethod
    def require_absolute(cls, value: Path) -> Path:
        # 상대 경로는 서버를 켠 위치에 따라 달라져 사진을 잃어버린 것처럼 보일 수 있다.
        if not value.is_absolute():
            raise ValueError("PHOTO_DIR은 절대 경로여야 합니다.")
        return value

    @field_validator("app_origin", "cors_origins")
    @classmethod
    def check_origins(cls, value: str) -> str:
        origins = [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
        if any(not o.startswith(("http://", "https://")) for o in origins):
            raise ValueError("Origin은 http:// 또는 https://로 시작해야 합니다.")
        return ",".join(origins)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o for o in self.cors_origins.split(",") if o]

    @property
    def allowed_origins(self) -> frozenset[str]:
        return frozenset([self.app_origin, *self.cors_origin_list])

    @property
    def database_url(self) -> URL:
        return URL.create(
            "mariadb+pymysql",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
