"""Versioned wording and answer context."""

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"


def upgrade() -> None:
    for name, length in (("language", 16), ("prompt", 140), ("source", 12)):
        op.add_column("profile_answers", sa.Column(name, sa.String(length)))
    op.add_column("profile_answers", sa.Column("prompt_version", sa.Integer()))
    op.create_table(
        "question_prompts",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("code", sa.String(32), primary_key=True),
        sa.Column("language", sa.String(16), primary_key=True),
        sa.Column("wording", sa.String(140), nullable=False),
        sa.Column("source", sa.String(12), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("swaps", sa.Integer(), nullable=False),
        sa.Column("followup", sa.Boolean(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("question_prompts")
    for name in ("language", "prompt", "source", "prompt_version"):
        op.drop_column("profile_answers", name)
