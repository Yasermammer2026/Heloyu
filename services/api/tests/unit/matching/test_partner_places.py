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
    assert no_place(Counts(active=active, total=total), DEFAULTS, final=final) == expected


def test_both_numbers_are_settings_and_the_cap_is_never_below_the_limit() -> None:
    assert (DEFAULTS.partner_limit, DEFAULTS.partner_cap) == (1, 5)
    three = Settings(partner_cap=3)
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
