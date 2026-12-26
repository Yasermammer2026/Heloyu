"""Count active partners under person locks and retain a unique circle membership."""

import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"
old = "uq_room_members_one_active_per_kind"
new = "uq_room_members_one_circle"


def upgrade() -> None:
    op.drop_index(old, table_name="room_members")
    op.drop_column("room_members", "holds_place")
    op.create_index(
        new,
        "room_members",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("left_at IS NULL AND kind='circle'"),
    )


def downgrade() -> None:
    op.drop_index(new, table_name="room_members")
    op.add_column(
        "room_members", sa.Column("holds_place", sa.Boolean(), nullable=False, server_default=sa.true())
    )
    op.execute("""WITH active AS (
        SELECT m.user_id,m.room_id,row_number() OVER (PARTITION BY m.user_id ORDER BY m.joined_at,m.room_id) AS position
        FROM room_members m WHERE m.kind='partner' AND m.left_at IS NULL AND NOT EXISTS
        (SELECT 1 FROM room_members other WHERE other.room_id=m.room_id AND other.left_at IS NULL AND other.on_break_at IS NOT NULL))
        UPDATE room_members m SET holds_place=EXISTS (SELECT 1 FROM active a WHERE a.room_id=m.room_id AND a.user_id=m.user_id AND a.position=1)
        WHERE m.kind='partner'""")
    op.create_index(
        old,
        "room_members",
        ["user_id", "kind"],
        unique=True,
        postgresql_where=sa.text("left_at IS NULL AND holds_place"),
    )
