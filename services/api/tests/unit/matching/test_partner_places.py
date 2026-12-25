"""The partner place rule (CIR-10): the normal limit counts active partnerships, the cap counts all of
them plus an open partner introduction, and the final yes checks only the cap."""

import uuid

import pytest
from pydantic import ValidationError

from heloyu.core.config import Settings
from heloyu.modules.introductions.partners import Counts, lock_key, no_place

DEFAULTS = Settings()


@pytest.mark.parametrize(
    ("active", "total", "final", "expected"),
    [
        (0, 0, False, None),  # nobody yet
        (0, 4, False, None),  # four on a break: one place left
        (1, 1, False, "partner_active"),  # a partner, no break
        (1, 1, True, None),  # an introduction open when a break ended still becomes a partnership
        (0, 5, False, "partners_full"),  # the cap, breaks included
        (0, 5, True, "partners_full"),  # the cap holds at the final yes too
        (2, 5, False, "partners_full"),  # the cap is named first: it is the reason no search is offered
    ],
)
def test_no_place(active: int, total: int, final: bool, expected: str | None) -> None:
    assert (
        no_place(Counts(active=active, total=total), Settings(partner_limit=1, partner_cap=5), final=final)
        == expected
    )


def test_both_numbers_are_settings_and_the_cap_is_never_below_the_limit() -> None:
    assert (DEFAULTS.partner_limit, DEFAULTS.partner_cap) == (5, 7)
    three = Settings(partner_limit=1, partner_cap=3)
    assert no_place(Counts(active=0, total=3), three) == "partners_full"
    assert no_place(Counts(active=0, total=2), three) is None
    with pytest.raises(ValidationError):
        Settings(partner_limit=2, partner_cap=1)
    with pytest.raises(ValidationError):
        Settings(partner_cap=0)


def test_lock_keys_are_stable_signed_64_bit_values() -> None:
    user = uuid.UUID("ffffffff-ffff-ffff-0000-000000000000")
    assert lock_key(user) == lock_key(uuid.UUID(str(user))) == -1
    assert -(2**63) <= lock_key(uuid.uuid4()) < 2**63


@pytest.mark.parametrize("limit", [1, 3, 5, 8])
def test_dynamic_active_limit_and_total(limit: int) -> None:
    settings = Settings(partner_limit=limit, partner_cap=limit + 2)
    assert no_place(Counts(limit - 1, limit + 1), settings) is None
    assert no_place(Counts(limit, limit), settings) == "partner_active"
    assert no_place(Counts(limit - 1, limit + 2), settings) == "partners_full"


def test_no_partner_first_before_the_cut() -> None:
    from heloyu.modules.matching.engine.rank import rank
    from tests.unit.matching.test_engine import NOW, A, arabic_speaker

    many = [arabic_speaker(i, partners=frozenset({uuid.UUID(int=42)})) for i in range(2, 55)]
    new = arabic_speaker(70, timezone="Asia/Tokyo", modes=frozenset({"text"}))
    assert rank(A, [*many, new], "partner", NOW, limit=1)[0].id == new.id
    assert rank(A, many, "partner", NOW, limit=1)[0].id == many[0].id
