"""Allow native and not advanced on spoken rows only."""

from alembic import op

revision = "0016"
down_revision = "0015"

_BASE = "level IS NULL OR level IN ('unknown','beginner','a1','a2','b1','b2','c1','c2')"


def _replace(rule: str) -> None:
    name = op.f("ck_user_languages_level_known")
    op.drop_constraint(name, "user_languages", type_="check")
    op.create_check_constraint(name, "user_languages", rule)


def upgrade() -> None:
    _replace(_BASE + " OR (role = 'spoken' AND level IN ('native','not_advanced'))")


def downgrade() -> None:
    op.execute(
        "UPDATE user_languages SET level=NULL WHERE role='spoken' AND level IN ('native','not_advanced')"
    )
    _replace(_BASE)
