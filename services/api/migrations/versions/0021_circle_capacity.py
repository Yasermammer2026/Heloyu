"""Replace single-circle uniqueness with locked membership counts."""

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"


def upgrade() -> None:
    op.drop_index("uq_room_members_one_circle", table_name="room_members")


def downgrade() -> None:
    # Preserve the oldest active seat and history when reverting to a single seat.
    op.execute("""WITH seats AS (
        SELECT room_id,user_id,row_number() OVER (PARTITION BY user_id ORDER BY joined_at,room_id) AS position
        FROM room_members WHERE kind='circle' AND left_at IS NULL)
        UPDATE room_members m SET left_at=now(),left_reason='left' FROM seats s
        WHERE m.room_id=s.room_id AND m.user_id=s.user_id AND s.position>1""")
    op.create_index(
        "uq_room_members_one_circle",
        "room_members",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("left_at IS NULL AND kind='circle'"),
    )
