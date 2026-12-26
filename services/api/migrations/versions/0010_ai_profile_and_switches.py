"""optional AI profile help and the staff pause switches (Phase 4.2)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-22 23:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD = "'terms', 'privacy', 'community_rules', 'adult_attestation', 'waitlist_contact', 'ai_assist'"
_NEW = _OLD + ", 'ai_profile'"


def _tags(name: str, length: int = 32) -> sa.Column[list[str]]:
    return sa.Column(
        name, postgresql.ARRAY(sa.String(length=length)), server_default=sa.text("'{}'"), nullable=False
    )


def upgrade() -> None:
    op.drop_constraint(op.f("ck_consent_records_kind_known"), "consent_records", type_="check")
    op.create_check_constraint(op.f("ck_consent_records_kind_known"), "consent_records", f"kind IN ({_NEW})")
    op.create_table(
        "profile_enrichments",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        _tags("topics"),
        _tags("communication"),
        _tags("motivations"),
        _tags("partner_preferences"),
        _tags("removed", 64),
        sa.Column("vocabulary_version", sa.Integer(), nullable=True),
        sa.Column("prompt_version", sa.String(length=32), nullable=True),
        sa.Column("model", sa.String(length=64), nullable=True),
        sa.Column(
            "requested_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "state IN ('pending', 'working', 'ready', 'failed')",
            name=op.f("ck_profile_enrichments_state_known"),
        ),
        sa.CheckConstraint("attempts >= 0", name=op.f("ck_profile_enrichments_attempts_positive")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_profile_enrichments_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_profile_enrichments")),
    )
    op.create_table(
        "feature_switches",
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.Column("paused", sa.Boolean(), nullable=False),
        sa.Column("changed_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("name IN ('ai_profile', 'matching')", name=op.f("ck_feature_switches_name_known")),
        sa.PrimaryKeyConstraint("name", name=op.f("pk_feature_switches")),
    )


def downgrade() -> None:
    op.drop_table("feature_switches")
    op.drop_table("profile_enrichments")
    op.execute("DELETE FROM consent_records WHERE kind = 'ai_profile'")
    op.drop_constraint(op.f("ck_consent_records_kind_known"), "consent_records", type_="check")
    op.create_check_constraint(op.f("ck_consent_records_kind_known"), "consent_records", f"kind IN ({_OLD})")
