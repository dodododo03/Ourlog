import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    UUID,
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from app.database import TABLE_OPTIONS, Base, utcnow


class Mood(StrEnum):
    HAPPY = "happy"
    CALM = "calm"
    EXCITED = "excited"
    LONGING = "longing"
    PROUD = "proud"
    TIRED = "tired"
    UPSET = "upset"


class Entry(Base):
    __tablename__ = "entries"
    __table_args__ = (
        Index("ix_entries_couple_date", "couple_id", "entry_date"),
        # 같은 요청이 다시 와도 일기가 하나만 생긴다.
        UniqueConstraint("author_id", "request_id", name="uq_entries_author_request"),
        CheckConstraint(
            "mood IN ('happy', 'calm', 'excited', 'longing', 'proud', 'tired', 'upset')",
            name="ck_entries_mood",
        ),
        TABLE_OPTIONS,
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    couple_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("couples.id", name="fk_entries_couple_id")
    )
    author_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_entries_author_id")
    )
    request_id: Mapped[uuid.UUID] = mapped_column(UUID)
    # 사용자 현지 날짜. 나머지 시각은 UTC다.
    entry_date: Mapped[date] = mapped_column(Date)
    mood: Mapped[str] = mapped_column(String(20))
    title: Mapped[str | None] = mapped_column(String(60))
    content: Mapped[str | None] = mapped_column(Text)
    # PHOTO_DIR 안의 파일 이름
    photo_path: Mapped[str | None] = mapped_column(String(100))
    photo_width: Mapped[int | None] = mapped_column(Integer)
    photo_height: Mapped[int | None] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=utcnow)


class Reaction(Base):
    __tablename__ = "reactions"
    __table_args__ = (
        UniqueConstraint("entry_id", "user_id", name="uq_reactions_entry_user"),
        TABLE_OPTIONS,
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    entry_id: Mapped[uuid.UUID] = mapped_column(
        UUID, ForeignKey("entries.id", name="fk_reactions_entry_id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_reactions_user_id")
    )
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=utcnow)
