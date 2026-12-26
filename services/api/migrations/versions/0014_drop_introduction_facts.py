"""drop the stored introduction facts: they are recomputed on every read (CIR-09, ADR 0010)

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-23 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0014"
down_revision: str | Sequence[str] | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("introductions", "facts")


def downgrade() -> None:
    # Back to 0013's shape (NOT NULL JSONB). The old snapshot is not restored: rows get an empty list,
    # which the 0013 code would show as "no facts". The temporary default only fills existing rows.
    op.add_column(
        "introductions",
        sa.Column(
            "facts",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.alter_column("introductions", "facts", server_default=None)
