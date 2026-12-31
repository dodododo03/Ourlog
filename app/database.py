from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

engine = create_engine(
    get_settings().database_url,
    # 충돌 후 다시 읽을 때 최신 값이 보여야 하므로 기본값 REPEATABLE READ를 쓰지 않는다.
    isolation_level="READ COMMITTED",
    pool_pre_ping=True,
    pool_recycle=1800,
    # DB 에러 로그에 일기 본문이나 해시 같은 바인딩 값이 찍히지 않게 한다.
    hide_parameters=True,
)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


# 모든 테이블 공통 옵션
TABLE_OPTIONS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_uca1400_ai_ci",
}


def utcnow() -> datetime:
    """DATETIME 컬럼에는 시간대가 없으므로 UTC 값을 시간대 표시 없이 저장한다."""
    return datetime.now(UTC).replace(tzinfo=None)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db
