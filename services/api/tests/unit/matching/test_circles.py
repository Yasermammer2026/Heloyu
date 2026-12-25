"""Circles in the engine (4.5; MAT-03, MAT-15, CIR-02). Acceptance: docs/phase-4-status.md, 4.5."""

import dataclasses
import uuid

from heloyu.modules.matching.engine.circles import form, strong, why_not_joining, why_not_together
from heloyu.modules.matching.engine.filters import REASONS, levels_fit, why_not
from heloyu.modules.matching.engine.person import Person
from tests.unit.matching.test_engine import ARZ, EN, person


def learners(*levels: str) -> list[Person]:
    return [person(n, target_level=level) for n, level in enumerate(levels, start=1)]


def test_a_circle_shares_the_exact_target_language_never_a_dialect_and_levels_that_fit() -> None:
    a, b = learners("a2", "b2")
    assert why_not(a, b, "circle") is None
    assert why_not(a, dataclasses.replace(b, target=ARZ), "circle") == "language"
    far = dataclasses.replace(b, target_level="c1")  # a2 to c1 is three steps
    assert why_not(a, far, "circle") == "level"
    assert why_not(far, a, "circle") == "level"
    assert "level" in REASONS
    # Partners don't need levels that fit: they help each other with different languages.
    assert why_not(a, dataclasses.replace(far, target=EN, spoken=frozenset({a.target})), "partner") is None


def test_an_unknown_level_fits_any_level() -> None:
    known, unknown = learners("beginner", "unknown")
    assert levels_fit(known, unknown)
    assert levels_fit(unknown, dataclasses.replace(known, target_level="c2"))


def test_every_pair_must_fit_not_just_each_with_the_first() -> None:
    a, b, c = learners("a2", "a2", "a2")
    assert why_not_together([a, b, c]) is None
    women_only = dataclasses.replace(b, comfortable_with="women", gender="woman")
    c_man = dataclasses.replace(c, gender="man")
    a_woman = dataclasses.replace(a, gender="woman")
    # a fits b and a fits c, but b (women only) doesn't fit c (a man).
    assert why_not(a_woman, women_only, "circle") is None
    assert why_not(a_woman, c_man, "circle") is None
    assert why_not_together([a_woman, women_only, c_man]) == "comfort"


def test_forming_prefers_a_group_with_a_strong_speaker_but_doesnt_require_one() -> None:
    anchor, b, c, d = learners("b1", "b1", "b2", "c1")
    assert strong(d)
    group = form(anchor, [b, c, d])
    assert group is not None
    assert d in group
    assert form(anchor, [b, c]) == [anchor, b, c]  # nobody strong: still a circle


def test_forming_skips_groups_where_any_pair_fails_and_returns_none_when_none_fit() -> None:
    anchor, b, c = learners("a2", "a2", "a2")
    blocked = dataclasses.replace(c, excluded=frozenset({b.id}))
    assert form(anchor, [b, blocked]) is None
    d = person(9, target_level="a2")
    assert form(anchor, [b, blocked, d]) == [anchor, b, d]
    assert form(anchor, [anchor, b]) is None  # the anchor is never counted twice


def test_a_newcomer_must_fit_every_member_whose_own_seat_doesnt_count_against_them() -> None:
    members = [
        dataclasses.replace(p, free_formats=frozenset({"partner"})) for p in learners("a2", "b1", "b2")
    ]
    newcomer = person(20, target_level="b1")
    assert why_not_joining(newcomer, members) is None
    assert why_not_joining(dataclasses.replace(newcomer, target_level="beginner"), members) == "level"
    excluded = dataclasses.replace(newcomer, excluded=frozenset({members[2].id}))
    assert why_not_joining(excluded, members) == "excluded"
    full = dataclasses.replace(newcomer, free_formats=frozenset({"partner"}))
    assert why_not_joining(full, members) == "capacity"  # the newcomer needs a free circle place
    assert why_not_joining(newcomer, []) is None
    assert uuid.UUID(int=1020) == newcomer.id


def test_test_people_share_a_circle_only_with_the_account_they_were_made_for() -> None:
    owner, b, c, d = learners("a2", "a2", "a2", "a2")
    first = dataclasses.replace(b, fictional=True, test_for=owner.id)
    second = dataclasses.replace(c, fictional=True, test_for=owner.id)
    assert why_not_together([owner, first, second]) is None
    assert why_not_together([first, second, dataclasses.replace(d, fictional=True, test_for=owner.id)]) == (
        "fictional"
    )
    assert why_not_together([owner, first, d]) == "fictional"  # d is real and not their account
    assert why_not_joining(second, [owner, first]) is None
    assert why_not_joining(second, [first, dataclasses.replace(d, fictional=True, test_for=owner.id)]) == (
        "fictional"
    )
    unowned = dataclasses.replace(c, fictional=True, test_for=None)
    assert why_not(unowned, dataclasses.replace(first, test_for=None), "circle") == "fictional"


def test_exchange_needs_exact_advanced_help_and_two_sides_but_levels_only_within_side() -> None:
    from tests.unit.matching.test_engine import AR, FR, arabic_speaker

    a, b = learners("a1", "b1")
    other = arabic_speaker(3, target_level="c2")
    assert why_not_together([a, b, other]) is None
    assert why_not_together([a, b, other, person(4), arabic_speaker(5, target_level="c1")]) is None
    assert why_not_together([a, dataclasses.replace(b, target_level="b2"), other]) == "level"
    assert why_not_together([a, b, dataclasses.replace(other, spoken=frozenset({ARZ}))]) == "language"
    weak = dataclasses.replace(AR, spoken_level="b2")
    assert why_not_together([a, b, dataclasses.replace(other, spoken=frozenset({weak}))]) == "help"
    assert why_not_together([a, b, dataclasses.replace(other, excluded=frozenset({a.id}))]) == "excluded"
    assert why_not_together([a, b, dataclasses.replace(other, comfortable_with="women")]) == "comfort"
    assert why_not_together([a, dataclasses.replace(b, spoken=frozenset({FR})), other]) == "language"
    assert (
        why_not_together(
            [a, dataclasses.replace(b, spoken=frozenset({dataclasses.replace(EN, spoken_level="a1")})), other]
        )
        is None
    )


def test_exchange_beats_backup_and_balances_five_in_rank_order() -> None:
    from itertools import permutations

    from heloyu.modules.matching.engine.rank import rank
    from tests.unit.matching.test_engine import NOW, arabic_speaker

    a, b, c, d = learners("a2", "a2", "a2", "a2")
    e, f = arabic_speaker(5), arabic_speaker(6)
    for pool in permutations([b, c, d, e, f]):
        by_id = {p.id: p for p in pool}
        group = form(a, [by_id[item.id] for item in rank(a, list(pool), "circle", NOW)], size=5)
        assert group is not None
        assert {p.id for p in group} == {a.id, b.id, c.id, e.id, f.id}
    assert form(a, [b, c, e]) == [a, b, e]
