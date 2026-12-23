"""partner break (CIR-10): a member's own break, and which partnership holds a person's place

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-23 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0015"
down_revision: str | Sequence[str] | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("room_members", sa.Column("on_break_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "room_members", sa.Column("holds_place", sa.Boolean(), nullable=False, server_default=sa.text("true"))
    )
    op.drop_index("uq_room_members_one_active_per_kind", table_name="room_members")
    op.create_index(
        "uq_room_members_one_active_per_kind",
        "room_members",
        ["user_id", "kind"],
        unique=True,
        postgresql_where=sa.text("left_at IS NULL AND holds_place"),
    )


def downgrade() -> None:
    # Back to one active partner room per person. Refused (by the index) while anyone has more than one;
    # end the extra partnerships first. The break columns go with their data.
    op.drop_index("uq_room_members_one_active_per_kind", table_name="room_members")
    op.create_index(
        "uq_room_members_one_active_per_kind",
        "room_members",
        ["user_id", "kind"],
        unique=True,
        postgresql_where=sa.text("left_at IS NULL"),
    )
    op.drop_column("room_members", "holds_place")
    op.drop_column("room_members", "on_break_at")
