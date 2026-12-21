"""The visibility policy, exhaustively: every tier against every relationship, blocks, empty lines."""

import uuid
from datetime import date

import pytest

from heloyu.modules.profiles.visibility import (
    DEFAULTS,
    FIELDS,
    NoRelationshipsYet,
    Tier,
    age_on,
    tier_of,
    visible_lines,
)

VALUES: dict[str, str | None] = {field: f"value of {field}" for field in FIELDS}


@pytest.mark.parametrize(
    ("tier", "relationship", "shown"),
    [
        (Tier.HIDDEN, "self", True),
        (Tier.HIDDEN, "close", False),
        (Tier.HIDDEN, "match", False),
        (Tier.HIDDEN, "none", False),
        (Tier.MATCHES, "self", True),
        (Tier.MATCHES, "close", True),
        (Tier.MATCHES, "match", True),
        (Tier.MATCHES, "none", False),
        (Tier.CLOSE, "self", True),
        (Tier.CLOSE, "close", True),
        (Tier.CLOSE, "match", False),
        (Tier.CLOSE, "none", False),
    ],
)
def test_each_tier_against_each_relationship(tier: Tier, relationship: str, shown: bool) -> None:
    tiers = dict.fromkeys(FIELDS, tier.value)
    result = visible_lines(VALUES, tiers, relationship)  # type: ignore[arg-type]
    assert (result == VALUES) is shown
    assert (result == {}) is not shown


def test_a_block_hides_everything_from_everyone_but_the_owner() -> None:
    tiers: dict[str, str] = dict.fromkeys(FIELDS, Tier.MATCHES.value)
    for relationship in ("close", "match", "none"):
        assert visible_lines(VALUES, tiers, relationship, blocked=True) == {}
    assert visible_lines(VALUES, tiers, "self", blocked=True) == VALUES


def test_defaults_apply_when_no_choice_was_made() -> None:
    assert {field: tier_of({}, field) for field in FIELDS} == DEFAULTS
    assert DEFAULTS["age"] is Tier.HIDDEN
    assert set(visible_lines(VALUES, {}, "match")) == {"home_region", "reason", "three_words", "university"}
    assert set(visible_lines(VALUES, {}, "close")) == {
        "home_region",
        "days",
        "reason",
        "three_words",
        "university",
    }


def test_empty_lines_are_never_shown_and_gender_is_not_a_line() -> None:
    values: dict[str, str | None] = {**VALUES, "home_region": None, "reason": "", "gender": "woman"}
    shown = visible_lines(values, {}, "close")
    assert "home_region" not in shown
    assert "reason" not in shown
    assert "gender" not in shown
    assert "gender" not in FIELDS


async def test_until_phase_4_everyone_but_the_owner_is_a_stranger() -> None:
    provider = NoRelationshipsYet()
    owner, other = uuid.uuid4(), uuid.uuid4()
    assert await provider.relationship(owner, owner) == "self"
    assert await provider.relationship(owner, other) == "none"
    assert await provider.blocked(owner, other) is False


@pytest.mark.parametrize(
    ("birth", "today", "age"),
    [
        (date(1997, 3, 5), date(2026, 3, 4), 28),
        (date(1997, 3, 5), date(2026, 3, 5), 29),
        (date(2000, 2, 29), date(2026, 2, 28), 25),
        (date(2000, 2, 29), date(2026, 3, 1), 26),
    ],
)
def test_age_counts_birthdays(birth: date, today: date, age: int) -> None:
    assert age_on(birth, today) == age
