from datetime import datetime

from sqlalchemy import DateTime, Index, LargeBinary
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RateLimit(Base):
    """최근 요청 시각. 서버가 여러 개 떠도 횟수를 함께 센다."""

    __tablename__ = "rate_limits"
    __table_args__ = (Index("ix_rate_limits_expires_at", "expires_at"),)

    # IP와 이메일을 그대로 남기지 않도록 해시만 저장한다.
    key: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    # DB 시계와 비교하므로 이 표만 시간대가 있는 시각을 쓴다.
    hits: Mapped[list[datetime]] = mapped_column(ARRAY(DateTime(timezone=True)))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
