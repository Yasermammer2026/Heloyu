"""A place is occupied by a partnership or an open introduction."""

import uuid

import pytest

from heloyu.core.config import Settings
from heloyu.modules.introductions.partners import Counts, lock_key, no_place


def test_default_active_limit() -> None:
    assert Settings().partner_limit == 5


def test_lock_keys_are_stable_signed_64_bit_values() -> None:
    user = uuid.UUID("ffffffff-ffff-ffff-0000-000000000000")
    assert lock_key(user) == lock_key(uuid.UUID(str(user))) == -1
    assert -(2**63) <= lock_key(uuid.uuid4()) < 2**63


@pytest.mark.parametrize("limit", [1, 3, 5, 8])
def test_dynamic_active_limit_and_pending(limit: int) -> None:
    settings = Settings(partner_limit=limit)
    assert no_place(Counts(0, 0), settings) is None
    assert no_place(Counts(limit - 1, 0), settings) is None
    assert no_place(Counts(limit - 1, 1), settings) == "answer_introduction"
    assert no_place(Counts(limit, 0), settings) == "partner_active"
    assert no_place(Counts(limit + 1, 0), settings) == "partner_active"


def test_no_partner_first_before_the_cut() -> None:
    from heloyu.modules.matching.engine.rank import rank
    from tests.unit.matching.test_engine import NOW, A, arabic_speaker

    many = [arabic_speaker(i, partners=frozenset({uuid.UUID(int=42)})) for i in range(2, 55)]
    new = arabic_speaker(70, timezone="Asia/Tokyo", modes=frozenset({"text"}))
    assert rank(A, [*many, new], "partner", NOW, limit=1)[0].id == new.id
    assert rank(A, many, "partner", NOW, limit=1)[0].id == many[0].id
