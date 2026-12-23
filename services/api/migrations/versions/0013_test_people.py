"""local test people for one development account (Phase 4.8)

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-23 01:18:53.771161

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0013"
down_revision: str | Sequence[str] | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "test_people",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column("behaviour", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "behaviour IN ('yes', 'not_now', 'silent')", name=op.f("ck_test_people_behaviour_known")
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name=op.f("fk_test_people_owner_id_users"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_test_people_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_test_people")),
    )
    op.create_index(op.f("ix_test_people_owner_id"), "test_people", ["owner_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_test_people_owner_id"), table_name="test_people")
    op.drop_table("test_people")
