"""Keep age eligibility at registration and country visibility private by default."""

import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"


def _check(table: str, key: str, condition: str) -> None:
    name = op.f(f"ck_{table}_{key}_known")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, condition)


def _rules(up: bool) -> None:
    gender = "prefer_not" if up else "another"
    extra = "" if up else ",'adult_attestation'"
    country = ",'home_country'" if up else ""
    _check("profiles", "gender", f"gender IS NULL OR gender IN ('woman','man','{gender}')")
    _check(
        "consent_records",
        "kind",
        f"kind IN ('terms','privacy','community_rules','waitlist_contact','ai_assist','ai_profile'{extra})",
    )
    _check(
        "profile_field_visibility",
        "field",
        f"field IN ('home_region','days','reason','age','three_words','university','photo'{country})",
    )


def upgrade() -> None:
    op.execute("UPDATE profiles SET gender=NULL WHERE gender='another'")
    op.execute("DELETE FROM consent_records WHERE kind='adult_attestation'")
    _rules(True)
    op.drop_column("users", "adult_attested_at")
    op.drop_column("profiles", "reason")


def downgrade() -> None:
    op.add_column("users", sa.Column("adult_attested_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("profiles", sa.Column("reason", sa.String(140), nullable=True))
    op.execute("UPDATE profiles SET gender=NULL WHERE gender='prefer_not'")
    op.execute("DELETE FROM profile_field_visibility WHERE field='home_country'")
    _rules(False)
