"""Allow verified memberships across universities without widening on rollback."""

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"


def _replace(students: bool) -> None:
    allowed = "'campus','country','world'" + (",'students'" if students else "")
    for table in ("preferences", "language_waitlist"):
        name = op.f(f"ck_{table}_scope_known")
        op.drop_constraint(name, table, type_="check")
        if not students:
            rows = sa.table(table, sa.column("scope", sa.String))
            op.execute(rows.update().where(rows.c.scope == "students").values(scope="campus"))
        op.create_check_constraint(name, table, f"scope IN ({allowed})")


def upgrade() -> None:
    _replace(True)


def downgrade() -> None:
    _replace(False)
