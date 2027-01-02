from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, utcnow


class PushSubscription(Base):
    """알림을 켠 기기 하나. 어떤 알림을 받을지도 기기마다 정한다."""

    __tablename__ = "push_subscriptions"
    __table_args__ = (
        UniqueConstraint("endpoint", name="uq_push_subscriptions_endpoint"),
        Index("ix_push_subscriptions_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_push_subscriptions_user_id", ondelete="CASCADE")
    )
    # 브라우저가 알려준 주소와 암호화 키
    endpoint: Mapped[str] = mapped_column(String(1000))
    p256dh: Mapped[str] = mapped_column(String(100))
    auth: Mapped[str] = mapped_column(String(30))
    reminder: Mapped[bool]
    partner: Mapped[bool]
    # 저녁 알림을 마지막으로 보낸 날(한국 날짜). 예약 작업이 두 번 실행돼도 한 번만 보낸다.
    reminded_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
