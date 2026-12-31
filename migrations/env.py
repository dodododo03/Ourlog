from alembic import context

import app.models  # noqa: F401  (모델을 Base.metadata에 등록)
from app.database import Base, engine

if context.is_offline_mode():
    raise SystemExit("오프라인 모드는 지원하지 않습니다.")

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
