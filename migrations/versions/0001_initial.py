"""PostgreSQL 첫 구조. MariaDB용 마이그레이션은 main 브랜치의 기록에 있다."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("nickname", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("email = lower(email)", name="ck_users_email_lower"),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("user_id", sa.BigInteger, nullable=False),
        sa.Column("token_hash", sa.LargeBinary, nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_sessions_token_hash"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_sessions_user_id", ondelete="CASCADE"
        ),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_table(
        "couples",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("started_on", sa.Date),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("ended_at", sa.DateTime),
    )
    op.create_table(
        "couple_members",
        sa.Column("user_id", sa.BigInteger, primary_key=True, autoincrement=False),
        sa.Column("couple_id", sa.BigInteger, nullable=False),
        sa.Column("slot", sa.SmallInteger, nullable=False),
        sa.Column("joined_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("couple_id", "slot", name="uq_couple_members_slot"),
        sa.CheckConstraint("slot IN (1, 2)", name="ck_couple_members_slot"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_couple_members_user_id"),
        sa.ForeignKeyConstraint(["couple_id"], ["couples.id"], name="fk_couple_members_couple_id"),
    )
    op.create_table(
        "couple_invites",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("couple_id", sa.BigInteger, nullable=False),
        sa.Column("created_by", sa.BigInteger, nullable=False),
        sa.Column("token_hash", sa.LargeBinary, nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("used_by", sa.BigInteger),
        sa.Column("used_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_couple_invites_token_hash"),
        sa.ForeignKeyConstraint(["couple_id"], ["couples.id"], name="fk_couple_invites_couple_id"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_couple_invites_created_by"),
        sa.ForeignKeyConstraint(["used_by"], ["users.id"], name="fk_couple_invites_used_by"),
    )
    op.create_index("ix_couple_invites_couple_id", "couple_invites", ["couple_id"])
    op.create_table(
        "entries",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column("couple_id", sa.BigInteger, nullable=False),
        sa.Column("author_id", sa.BigInteger, nullable=False),
        sa.Column("request_id", sa.UUID, nullable=False),
        sa.Column("entry_date", sa.Date, nullable=False),
        sa.Column("mood", sa.String(20), nullable=False),
        sa.Column("title", sa.String(60)),
        sa.Column("content", sa.Text),
        sa.Column("photo_path", sa.String(100)),
        sa.Column("photo_width", sa.Integer),
        sa.Column("photo_height", sa.Integer),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("author_id", "request_id", name="uq_entries_author_request"),
        sa.CheckConstraint(
            "mood IN ('happy', 'calm', 'excited', 'longing', 'proud', 'tired', 'upset')",
            name="ck_entries_mood",
        ),
        sa.ForeignKeyConstraint(["couple_id"], ["couples.id"], name="fk_entries_couple_id"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], name="fk_entries_author_id"),
    )
    op.create_index("ix_entries_couple_date", "entries", ["couple_id", "entry_date"])
    op.create_table(
        "reactions",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("entry_id", sa.UUID, nullable=False),
        sa.Column("user_id", sa.BigInteger, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("entry_id", "user_id", name="uq_reactions_entry_user"),
        sa.ForeignKeyConstraint(
            ["entry_id"], ["entries.id"], name="fk_reactions_entry_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_reactions_user_id"),
    )
    op.create_table(
        "rate_limits",
        sa.Column("key", sa.LargeBinary, primary_key=True),
        sa.Column("hits", ARRAY(sa.DateTime(timezone=True)), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rate_limits_expires_at", "rate_limits", ["expires_at"])


def downgrade() -> None:
    # 일기를 지우는 명령이 되지 않도록, 일기가 있으면 멈춘다.
    count = op.get_bind().scalar(sa.text("SELECT count(*) FROM entries"))
    if count:
        raise RuntimeError(f"entries에 일기 {count}개가 있어 중단합니다. 먼저 백업해 주세요.")
    for table in (
        "rate_limits", "reactions", "entries", "couple_invites",
        "couple_members", "couples", "sessions", "users",
    ):
        op.drop_table(table)
