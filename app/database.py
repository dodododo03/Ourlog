import time
from collections.abc import Iterator
from datetime import UTC, datetime

import psycopg
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

engine = create_engine(
    get_settings().app_db_url,
    # 충돌 후 다시 읽을 때 최신 값이 보여야 한다.
    isolation_level="READ COMMITTED",
    # Neon은 5분 쉬면 잠들면서 연결을 끊는다. 쓰기 전에 살아 있는지 보고, 오래된 연결은 버린다.
    pool_pre_ping=True,
    pool_recycle=240,
    pool_size=5,
    max_overflow=5,
    pool_timeout=10,
    # DB 에러 로그에 일기 본문이나 해시 같은 바인딩 값이 찍히지 않게 한다.
    hide_parameters=True,
    connect_args={
        "connect_timeout": 8,
        # pooled 주소는 쿼리마다 실제 연결이 바뀔 수 있어 준비된 문장을 남기지 않는다.
        "prepare_threshold": None,
    },
)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


@event.listens_for(engine, "do_connect")
def connect_with_retry(dialect, record, args, params):
    """잠든 DB가 깨어나는 동안 첫 연결이 실패할 수 있어 한 번 더 시도한다.

    연결할 때만 다시 시도하므로 쓰기가 두 번 실행되지 않는다.
    """
    try:
        return dialect.connect(*args, **params)
    except psycopg.OperationalError:
        time.sleep(1)
        return dialect.connect(*args, **params)


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    """시각 컬럼에는 시간대가 없으므로 UTC 값을 시간대 표시 없이 저장한다."""
    return datetime.now(UTC).replace(tzinfo=None)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db
