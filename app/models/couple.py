from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    SmallInteger,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, utcnow


class Couple(Base):
    __tablename__ = "couples"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    started_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # 한 명이 나가면 공간이 닫히고, 각자 쓴 일기만 보관함에 남는다.
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)


class CoupleMember(Base):
    __tablename__ = "couple_members"
    __table_args__ = (
        # 자리가 1번과 2번뿐이라 DB가 세 번째 사람을 거부한다.
        UniqueConstraint("couple_id", "slot", name="uq_couple_members_slot"),
        CheckConstraint("slot IN (1, 2)", name="ck_couple_members_slot"),
    )

    # user_id가 기본 키라서 한 사람은 한 공간에만 속한다.
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_couple_members_user_id"),
        primary_key=True,
        autoincrement=False,
    )
    couple_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("couples.id", name="fk_couple_members_couple_id")
    )
    slot: Mapped[int] = mapped_column(SmallInteger)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CoupleInvite(Base):
    __tablename__ = "couple_invites"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_couple_invites_token_hash"),
        Index("ix_couple_invites_couple_id", "couple_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    couple_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("couples.id", name="fk_couple_invites_couple_id")
    )
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_couple_invites_created_by")
    )
    token_hash: Mapped[bytes] = mapped_column(LargeBinary)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_couple_invites_used_by")
    )
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
