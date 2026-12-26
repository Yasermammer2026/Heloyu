"""Preserve starters with both prepared and answered questions."""

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"


def upgrade() -> None:
    for table in ("question_prompts", "profile_answers"):
        op.add_column(
            table, sa.Column("starters", sa.ARRAY(sa.String(64)), nullable=False, server_default="{}")
        )


def downgrade() -> None:
    for table in ("question_prompts", "profile_answers"):
        op.drop_column(table, "starters")
