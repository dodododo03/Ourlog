from datetime import datetime

from sqlalchemy import BigInteger, String, UniqueConstraint
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from app.database import TABLE_OPTIONS, Base, utcnow


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email", name="uq_users_email"), TABLE_OPTIONS)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # 기본 콜레이션은 é와 e를 같게 보므로, 다른 이메일이 중복 처리되지 않게 bin을 쓴다.
    email: Mapped[str] = mapped_column(String(254, collation="utf8mb4_bin"))
    password_hash: Mapped[str] = mapped_column(String(255))
    nickname: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=utcnow)
