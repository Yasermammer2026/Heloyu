"""partner introductions, circles, pair exclusions, rooms and Close grants (Phase 4.4, 4.5)

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-22 23:50:41.211990

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("profiles", sa.Column("hello", sa.String(length=140), nullable=True))
    op.create_table(
        "close_grants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("viewer_id", sa.Uuid(), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("owner_id <> viewer_id", name=op.f("ck_close_grants_not_self")),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= granted_at",
            name=op.f("ck_close_grants_revoked_after_granted"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name=op.f("fk_close_grants_owner_id_users"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["viewer_id"], ["users.id"], name=op.f("fk_close_grants_viewer_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_close_grants")),
    )
    op.create_index("ix_close_grants_viewer_id", "close_grants", ["viewer_id"], unique=False)
    op.create_index(
        "uq_close_grants_one_active",
        "close_grants",
        ["owner_id", "viewer_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_table(
        "introductions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("language_id", sa.Uuid(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("rules_version", sa.String(length=32), nullable=False),
        sa.Column("facts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(state = 'offered') = (closed_at IS NULL)", name=op.f("ck_introductions_closed_when_done")
        ),
        sa.CheckConstraint("format IN ('partner', 'circle')", name=op.f("ck_introductions_format_known")),
        sa.CheckConstraint(
            "state IN ('offered', 'accepted', 'declined', 'expired', 'cancelled')",
            name=op.f("ck_introductions_state_known"),
        ),
        sa.CheckConstraint("expires_at > created_at", name=op.f("ck_introductions_expires_after_created")),
        sa.ForeignKeyConstraint(
            ["language_id"],
            ["languages.id"],
            name=op.f("fk_introductions_language_id_languages"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_introductions")),
    )
    op.create_index(
        "ix_introductions_offered_expiry",
        "introductions",
        ["expires_at"],
        unique=False,
        postgresql_where=sa.text("state = 'offered'"),
    )
    op.create_table(
        "match_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("language_id", sa.Uuid(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("paused_reason", sa.String(length=16), nullable=True),
        sa.Column("expiries_in_a_row", sa.Integer(), nullable=False),
        sa.Column(
            "waiting_since", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(state = 'paused') = (paused_reason IS NOT NULL)",
            name=op.f("ck_match_requests_paused_has_reason"),
        ),
        sa.CheckConstraint("format IN ('partner', 'circle')", name=op.f("ck_match_requests_format_known")),
        sa.CheckConstraint(
            "paused_reason IS NULL OR paused_reason IN ('self', 'expired_twice')",
            name=op.f("ck_match_requests_paused_reason_known"),
        ),
        sa.CheckConstraint(
            "state IN ('waiting', 'paused', 'matched', 'cancelled')",
            name=op.f("ck_match_requests_state_known"),
        ),
        sa.CheckConstraint("expiries_in_a_row >= 0", name=op.f("ck_match_requests_expiries_positive")),
        sa.ForeignKeyConstraint(
            ["language_id"],
            ["languages.id"],
            name=op.f("fk_match_requests_language_id_languages"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_match_requests_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_match_requests")),
    )
    op.create_index(op.f("ix_match_requests_user_id"), "match_requests", ["user_id"], unique=False)
    op.create_index(
        "uq_match_requests_one_open_per_format",
        "match_requests",
        ["user_id", "format"],
        unique=True,
        postgresql_where=sa.text("state IN ('waiting', 'paused')"),
    )
    op.create_table(
        "pair_exclusions",
        sa.Column("user_low", sa.Uuid(), nullable=False),
        sa.Column("user_high", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(length=16), nullable=False),
        sa.Column("until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(reason IN ('blocked', 'ended')) = (until IS NULL)",
            name=op.f("ck_pair_exclusions_never_for_blocks_and_ends"),
        ),
        sa.CheckConstraint(
            "reason IN ('not_now', 'expired', 'blocked', 'ended')",
            name=op.f("ck_pair_exclusions_reason_known"),
        ),
        sa.CheckConstraint("user_low < user_high", name=op.f("ck_pair_exclusions_ordered")),
        sa.ForeignKeyConstraint(
            ["user_high"], ["users.id"], name=op.f("fk_pair_exclusions_user_high_users"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_low"], ["users.id"], name=op.f("fk_pair_exclusions_user_low_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_low", "user_high", name=op.f("pk_pair_exclusions")),
    )
    op.create_index("ix_pair_exclusions_user_high", "pair_exclusions", ["user_high"], unique=False)
    op.create_table(
        "introduction_participants",
        sa.Column("introduction_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("open", sa.Boolean(), nullable=False),
        sa.Column("response", sa.String(length=16), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notify_after", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(response = 'pending') = (responded_at IS NULL)",
            name=op.f("ck_introduction_participants_responded_when_answered"),
        ),
        sa.CheckConstraint(
            "format IN ('partner', 'circle')", name=op.f("ck_introduction_participants_format_known")
        ),
        sa.CheckConstraint(
            "response IN ('pending', 'accepted', 'declined')",
            name=op.f("ck_introduction_participants_response_known"),
        ),
        sa.ForeignKeyConstraint(
            ["introduction_id"],
            ["introductions.id"],
            name=op.f("fk_introduction_participants_introduction_id_introductions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_introduction_participants_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("introduction_id", "user_id", name=op.f("pk_introduction_participants")),
    )
    op.create_index(
        "ix_introduction_participants_notice_due",
        "introduction_participants",
        ["notify_after"],
        unique=False,
        postgresql_where=sa.text("open AND notified_at IS NULL AND notify_after IS NOT NULL"),
    )
    op.create_index(
        "ix_introduction_participants_user_id", "introduction_participants", ["user_id"], unique=False
    )
    op.create_index(
        "uq_introduction_participants_one_open_per_format",
        "introduction_participants",
        ["user_id", "format"],
        unique=True,
        postgresql_where=sa.text("open"),
    )
    op.create_table(
        "rooms",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("language_id", sa.Uuid(), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("introduction_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind IN ('partner', 'circle')", name=op.f("ck_rooms_kind_known")),
        sa.CheckConstraint("capacity BETWEEN 2 AND 5", name=op.f("ck_rooms_capacity_range")),
        sa.ForeignKeyConstraint(
            ["introduction_id"],
            ["introductions.id"],
            name=op.f("fk_rooms_introduction_id_introductions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["language_id"],
            ["languages.id"],
            name=op.f("fk_rooms_language_id_languages"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rooms")),
        sa.UniqueConstraint("introduction_id", name=op.f("uq_rooms_introduction_id")),
    )
    op.add_column("introductions", sa.Column("room_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_introductions_room_id"), "introductions", ["room_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_introductions_room_id_rooms"),
        "introductions",
        "rooms",
        ["room_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "room_members",
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("left_reason", sa.String(length=16), nullable=True),
        sa.CheckConstraint("kind IN ('partner', 'circle')", name=op.f("ck_room_members_kind_known")),
        sa.CheckConstraint(
            "left_reason IS NULL OR left_reason IN ('left', 'ended', 'blocked', 'removed', 'deleted')",
            name=op.f("ck_room_members_left_reason_known"),
        ),
        sa.ForeignKeyConstraint(
            ["room_id"], ["rooms.id"], name=op.f("fk_room_members_room_id_rooms"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_room_members_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("room_id", "user_id", name=op.f("pk_room_members")),
    )
    op.create_index("ix_room_members_user_id", "room_members", ["user_id"], unique=False)
    op.create_index(
        "uq_room_members_one_active_per_kind",
        "room_members",
        ["user_id", "kind"],
        unique=True,
        postgresql_where=sa.text("left_at IS NULL"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "uq_room_members_one_active_per_kind",
        table_name="room_members",
        postgresql_where=sa.text("left_at IS NULL"),
    )
    op.drop_index("ix_room_members_user_id", table_name="room_members")
    op.drop_table("room_members")
    op.drop_constraint(op.f("fk_introductions_room_id_rooms"), "introductions", type_="foreignkey")
    op.drop_index(op.f("ix_introductions_room_id"), table_name="introductions")
    op.drop_column("introductions", "room_id")
    op.drop_table("rooms")
    op.drop_index(
        "uq_introduction_participants_one_open_per_format",
        table_name="introduction_participants",
        postgresql_where=sa.text("open"),
    )
    op.drop_index("ix_introduction_participants_user_id", table_name="introduction_participants")
    op.drop_index(
        "ix_introduction_participants_notice_due",
        table_name="introduction_participants",
        postgresql_where=sa.text("open AND notified_at IS NULL AND notify_after IS NOT NULL"),
    )
    op.drop_table("introduction_participants")
    op.drop_index("ix_pair_exclusions_user_high", table_name="pair_exclusions")
    op.drop_table("pair_exclusions")
    op.drop_index(
        "uq_match_requests_one_open_per_format",
        table_name="match_requests",
        postgresql_where=sa.text("state IN ('waiting', 'paused')"),
    )
    op.drop_index(op.f("ix_match_requests_user_id"), table_name="match_requests")
    op.drop_table("match_requests")
    op.drop_index(
        "ix_introductions_offered_expiry",
        table_name="introductions",
        postgresql_where=sa.text("state = 'offered'"),
    )
    op.drop_table("introductions")
    op.drop_index(
        "uq_close_grants_one_active",
        table_name="close_grants",
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.drop_index("ix_close_grants_viewer_id", table_name="close_grants")
    op.drop_table("close_grants")
    op.drop_column("profiles", "hello")
