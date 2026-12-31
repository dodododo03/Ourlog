"""entries를 커플 일기 구조로 다시 만든다"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

TABLE_OPTIONS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_uca1400_ai_ci",
}


def _drop_empty_entries() -> None:
    # 1인용 일기와 커플 일기는 서로 옮길 수 없는 구조라, 일기가 있으면 지우지 않고 멈춘다.
    count = op.get_bind().scalar(sa.text("SELECT COUNT(*) FROM entries"))
    if count:
        raise RuntimeError(f"entries에 일기 {count}개가 있어 중단합니다. 먼저 백업해 주세요.")
    op.drop_table("entries")


def upgrade() -> None:
    _drop_empty_entries()
    op.create_table(
        "entries",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column("couple_id", sa.BigInteger, nullable=False),
        sa.Column("author_id", sa.BigInteger, nullable=False),
        sa.Column("request_id", sa.UUID, nullable=False),
        sa.Column("entry_date", sa.Date, nullable=False),
        sa.Column("mood", sa.String(20), nullable=False),
        sa.Column("title", sa.String(60), nullable=True),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("photo_path", sa.String(100), nullable=True),
        sa.Column("photo_width", sa.Integer, nullable=True),
        sa.Column("photo_height", sa.Integer, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Index("ix_entries_couple_date", "couple_id", "entry_date"),
        sa.UniqueConstraint("author_id", "request_id", name="uq_entries_author_request"),
        sa.CheckConstraint(
            "mood IN ('happy', 'calm', 'excited', 'longing', 'proud', 'tired', 'upset')",
            name="ck_entries_mood",
        ),
        sa.ForeignKeyConstraint(["couple_id"], ["couples.id"], name="fk_entries_couple_id"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], name="fk_entries_author_id"),
        **TABLE_OPTIONS,
    )


def downgrade() -> None:
    _drop_empty_entries()
    op.create_table(
        "entries",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger, nullable=False),
        sa.Column("entry_date", sa.Date, nullable=False),
        sa.Column("mood", sa.String(20), nullable=False),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.UniqueConstraint("user_id", "entry_date", name="uq_entries_user_date"),
        sa.CheckConstraint(
            "mood IN ('great', 'good', 'okay', 'bad', 'awful')", name="ck_entries_mood"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_entries_user_id", ondelete="CASCADE"
        ),
        **TABLE_OPTIONS,
    )
