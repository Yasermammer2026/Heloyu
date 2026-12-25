"""A return requires readiness on both sides."""

import sqlalchemy as sa
from alembic import op

revision = "0025"
down_revision = "0024"


def upgrade() -> None:
    op.add_column("room_members", sa.Column("ready_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("room_members", "ready_at")
