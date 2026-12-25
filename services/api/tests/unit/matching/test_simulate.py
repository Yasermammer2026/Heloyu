"""The synthetic population simulator (brief 4.3): seeded, so the report is reproducible, and every pair it
makes passes the hard filters."""

import uuid
from pathlib import Path
from typing import Any

import pytest

from heloyu.modules.matching import simulate
from heloyu.modules.matching.engine.filters import why_not
from heloyu.modules.matching.engine.person import Person
from heloyu.modules.matching.engine.rank import Ranked, rank
from heloyu.modules.matching.engine.rules import BASELINE, PRACTICAL


def test_the_same_seed_gives_the_same_people_and_report() -> None:
    assert simulate.population(60, 7) == simulate.population(60, 7)
    assert simulate.population(60, 7) != simulate.population(60, 8)
    assert simulate.report([40], 3) == simulate.report([40], 3)


def test_supply_is_uneven_and_every_group_is_present() -> None:
    people = simulate.population(400, 1)
    groups = [group for item in people for group in item.groups]
    assert groups.count("learns_arabic") > 2 * groups.count("learns_english")
    for group in ("women_only", "night_shift", "speaks_a_dialect"):
        assert group in groups


def test_pairs_are_eligible_and_nobody_is_matched_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    people = simulate.population(120, 5)
    by_id = {item.person.id: item.person for item in people}
    made: list[tuple[uuid.UUID, uuid.UUID]] = []

    def recording(me: Person, others: list[Person], *args: Any, **kwargs: Any) -> list[Ranked]:
        best = rank(me, others, *args, **kwargs)
        if best:
            made.append((me.id, best[0].id))
        return best

    monkeypatch.setattr(simulate, "rank", recording)
    outcome = simulate.run(people, BASELINE, "baseline")
    assert outcome.matched == 2 * len(made)
    seen = [person for pair in made for person in pair]
    assert len(seen) == len(set(seen))
    for a, b in made:
        assert why_not(by_id[a], by_id[b]) is None
    assert outcome.by_group["everyone"][0] == outcome.matched


def test_the_report_compares_two_weightings_and_says_nothing_is_final(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    simulate.main(["--sizes", "30", "--seed", "2", "--out", str(out)])
    text = out.read_text(encoding="utf-8")
    assert "baseline (MAT-06)" in text
    assert "practical" in text
    assert "previous" in text
    assert "no weights are final" in text
    assert "women_only" in text
    assert BASELINE != PRACTICAL


def test_people_with_nobody_eligible_are_reported_by_cause(capsys: pytest.CaptureFixture[str]) -> None:
    lonely = simulate.population(3, 11)
    assert simulate._never(lonely)  # three people rarely include a complementary pair
    simulate.main(["--sizes", "3", "--seed", "11"])
    assert "nobody eligible at all" in capsys.readouterr().out


def test_circle_trial_counts_people_once_and_reports_wait() -> None:
    from heloyu.modules.matching.simulate import circle_trial

    for exchange in (True, False):
        total, mean, backup, waited = circle_trial(50, 42, exchange)
        assert 0 < total <= 50
        assert total % 3 == 0
        assert mean >= 0
        assert 0 <= waited <= total
        assert 0 <= backup <= total if exchange else backup == 0


def test_uneven_supply_prefers_a_first_partner() -> None:
    from heloyu.modules.matching.simulate import uneven_partners

    assert uneven_partners(1) == (20, 10, 0, 190)
    assert uneven_partners(5) == (60, 50, 100 / 60, 150)


def test_second_seat_and_immediate_circle_supply() -> None:
    from heloyu.modules.matching.simulate import circle_supply

    assert circle_supply(200, 10, 1, 7) == (210, 30, 6.26, 10)
    assert circle_supply(200, 10, 2, 0) == (210, 50, 0, 20)
    assert circle_supply(100, 100, 2, 0) == (200, 200, 0, 115)
    assert circle_supply(0, 0, 1, 0) == (0, 0, 0, 0)


def test_students_can_find_reciprocal_learners_across_universities() -> None:
    from heloyu.modules.matching.simulate import university_trial

    assert [university_trial(scope) for scope in ("campus", "students", "world")] == [2, 5, 5]
