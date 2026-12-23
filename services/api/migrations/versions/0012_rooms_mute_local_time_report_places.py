"""rooms: private mute, local time choice, report places and hello evidence (Phase 4.6)

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-23 01:04:12.316574

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0012"
down_revision: str | Sequence[str] | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reports", sa.Column("room_id", sa.Uuid(), nullable=True))
    op.add_column("reports", sa.Column("introduction_id", sa.Uuid(), nullable=True))
    op.add_column("reports", sa.Column("hello_snapshot", sa.String(length=140), nullable=True))
    op.create_foreign_key(
        op.f("fk_reports_introduction_id_introductions"),
        "reports",
        "introductions",
        ["introduction_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        op.f("fk_reports_room_id_rooms"), "reports", "rooms", ["room_id"], ["id"], ondelete="SET NULL"
    )
    op.drop_constraint(op.f("ck_reports_context_known"), "reports", type_="check")
    op.create_check_constraint(
        op.f("ck_reports_context_known"), "reports", "context IN ('profile', 'introduction', 'room', 'hello')"
    )
    op.create_check_constraint(
        op.f("ck_reports_hello_snapshot_length"), "reports", "char_length(hello_snapshot) <= 140"
    )
    op.add_column("room_members", sa.Column("muted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "user_settings",
        sa.Column("share_local_time", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("user_settings", "share_local_time")
    op.drop_column("room_members", "muted_at")
    op.drop_constraint(op.f("ck_reports_hello_snapshot_length"), "reports", type_="check")
    op.drop_constraint(op.f("ck_reports_context_known"), "reports", type_="check")
    # Reports are kept; only where they were made from is forgotten.
    op.execute("UPDATE reports SET context = 'profile' WHERE context <> 'profile'")
    op.create_check_constraint(op.f("ck_reports_context_known"), "reports", "context IN ('profile')")
    op.drop_constraint(op.f("fk_reports_room_id_rooms"), "reports", type_="foreignkey")
    op.drop_constraint(op.f("fk_reports_introduction_id_introductions"), "reports", type_="foreignkey")
    op.drop_column("reports", "hello_snapshot")
    op.drop_column("reports", "introduction_id")
    op.drop_column("reports", "room_id")
