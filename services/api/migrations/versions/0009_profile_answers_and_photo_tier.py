"""profile answers and the photo visibility tier (Phase 4.1)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-22 22:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_LINES = "'home_region', 'days', 'reason', 'age', 'three_words', 'university'"


def upgrade() -> None:
    op.create_table(
        "profile_answers",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.String(length=32), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("body", sa.String(length=300), nullable=True),
        sa.Column(
            "choices", postgresql.ARRAY(sa.String(length=24)), server_default=sa.text("'{}'"), nullable=False
        ),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "question ~ '^[a-z][a-z_]{1,31}$'", name=op.f("ck_profile_answers_question_format")
        ),
        sa.CheckConstraint(
            "state IN ('draft', 'answered', 'not_sure')", name=op.f("ck_profile_answers_state_known")
        ),
        sa.CheckConstraint("revision >= 1", name=op.f("ck_profile_answers_revision_positive")),
        sa.CheckConstraint(
            "state <> 'not_sure' OR (body IS NULL AND cardinality(choices) = 0)",
            name=op.f("ck_profile_answers_not_sure_empty"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_profile_answers_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "question", name=op.f("pk_profile_answers")),
    )
    # The photo gets its own tier; no rows are added, so every existing photo stays Hidden (the default).
    op.drop_constraint(
        op.f("ck_profile_field_visibility_field_known"), "profile_field_visibility", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_profile_field_visibility_field_known"),
        "profile_field_visibility",
        f"field IN ({_LINES}, 'photo')",
    )


def downgrade() -> None:
    op.execute("DELETE FROM profile_field_visibility WHERE field = 'photo'")
    op.drop_constraint(
        op.f("ck_profile_field_visibility_field_known"), "profile_field_visibility", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_profile_field_visibility_field_known"), "profile_field_visibility", f"field IN ({_LINES})"
    )
    op.drop_table("profile_answers")
