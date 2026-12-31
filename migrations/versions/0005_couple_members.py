"""couple_members 테이블"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TABLE_OPTIONS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_uca1400_ai_ci",
}


def upgrade() -> None:
    op.create_table(
        "couple_members",
        sa.Column("user_id", sa.BigInteger, primary_key=True, autoincrement=False),
        sa.Column("couple_id", sa.BigInteger, nullable=False),
        sa.Column("slot", sa.SmallInteger, nullable=False),
        sa.Column("joined_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.UniqueConstraint("couple_id", "slot", name="uq_couple_members_slot"),
        sa.CheckConstraint("slot IN (1, 2)", name="ck_couple_members_slot"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_couple_members_user_id"),
        sa.ForeignKeyConstraint(
            ["couple_id"], ["couples.id"], name="fk_couple_members_couple_id"
        ),
        **TABLE_OPTIONS,
    )


def downgrade() -> None:
    op.drop_table("couple_members")
