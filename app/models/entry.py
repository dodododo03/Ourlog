from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from app.database import TABLE_OPTIONS, Base, utcnow


class Mood(StrEnum):
    GREAT = "great"
    GOOD = "good"
    OKAY = "okay"
    BAD = "bad"
    AWFUL = "awful"


class Entry(Base):
    __tablename__ = "entries"
    __table_args__ = (
        # 하루에 일기 하나. 월별 조회와 검색의 사용자 필터도 이 인덱스를 쓴다.
        UniqueConstraint("user_id", "entry_date", name="uq_entries_user_date"),
        CheckConstraint(
            "mood IN ('great', 'good', 'okay', 'bad', 'awful')", name="ck_entries_mood"
        ),
        TABLE_OPTIONS,
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_entries_user_id", ondelete="CASCADE")
    )
    # 사용자 현지 날짜. 나머지 시각은 UTC다.
    entry_date: Mapped[date] = mapped_column(Date)
    mood: Mapped[str] = mapped_column(String(20))
    content: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=utcnow)
