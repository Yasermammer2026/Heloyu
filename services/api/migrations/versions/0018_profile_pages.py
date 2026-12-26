"""Owner-controlled multilingual profiles."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0018"
down_revision = "0017"


def upgrade() -> None:
    op.add_column("reports", sa.Column("page_snapshot", sa.Text()))
    op.create_table(
        "profile_pages",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("language", sa.String(16), primary_key=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("prompt_version", sa.Integer(), nullable=False),
        sa.Column("outdated", sa.Boolean(), nullable=False),
        *(
            sa.Column(key, JSONB(), nullable=False)
            for key in ("inputs", "draft", "published", "tiers", "edited")
        ),
    )


def downgrade() -> None:
    op.drop_table("profile_pages")
    op.drop_column("reports", "page_snapshot")
