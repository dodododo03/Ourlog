"""couple_invites 테이블"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

TABLE_OPTIONS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_uca1400_ai_ci",
}


def upgrade() -> None:
    op.create_table(
        "couple_invites",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("couple_id", sa.BigInteger, nullable=False),
        sa.Column("created_by", sa.BigInteger, nullable=False),
        sa.Column("token_hash", mysql.BINARY(32), nullable=False),
        sa.Column("expires_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("used_by", sa.BigInteger, nullable=True),
        sa.Column("used_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_couple_invites_token_hash"),
        sa.Index("ix_couple_invites_couple_id", "couple_id"),
        sa.ForeignKeyConstraint(
            ["couple_id"], ["couples.id"], name="fk_couple_invites_couple_id"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_couple_invites_created_by"
        ),
        sa.ForeignKeyConstraint(["used_by"], ["users.id"], name="fk_couple_invites_used_by"),
        **TABLE_OPTIONS,
    )


def downgrade() -> None:
    op.drop_table("couple_invites")
