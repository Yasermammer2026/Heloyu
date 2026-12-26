"""Exchange circles and individual backup preference."""

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
tables = {"rooms": "kind", "introductions": "format"}


def upgrade() -> None:
    op.add_column(
        "preferences", sa.Column("exchange_only", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    for table, column in tables.items():
        op.add_column(table, sa.Column("circle_kind", sa.String(16)))
        op.add_column(
            table,
            sa.Column("second_language_id", sa.Uuid(), sa.ForeignKey("languages.id", ondelete="RESTRICT")),
        )
        relation = sa.table(table, sa.column("circle_kind"), sa.column(column))
        op.execute(
            relation.update().where(relation.c[column] == "circle").values(circle_kind="same_language")
        )
        op.create_check_constraint(
            "circle_languages",
            table,
            f"({column}='partner' AND circle_kind IS NULL AND second_language_id IS NULL) OR ({column}='circle' AND circle_kind IS NOT NULL AND ((circle_kind='same_language' AND second_language_id IS NULL) OR (circle_kind='exchange' AND second_language_id IS NOT NULL AND second_language_id<>language_id)))",
        )


def downgrade() -> None:
    for table in tables:
        op.drop_constraint("circle_languages", table, type_="check")
        op.drop_column(table, "second_language_id")
        op.drop_column(table, "circle_kind")
    op.drop_column("preferences", "exchange_only")
