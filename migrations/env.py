from alembic import context
from sqlalchemy import create_engine, pool

import app.models  # noqa: F401  (모델을 Base.metadata에 등록)
from app.config import get_settings
from app.database import Base

if context.is_offline_mode():
    raise SystemExit("오프라인 모드는 지원하지 않습니다.")

# 표를 바꾸는 작업은 pooled 주소에서 안전하지 않아 direct 주소를 쓴다.
engine = create_engine(
    get_settings().migration_db_url, poolclass=pool.NullPool, connect_args={"connect_timeout": 15}
)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
