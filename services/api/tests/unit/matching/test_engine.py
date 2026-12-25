"""The matching engine on its own (4.3; MAT-04 to 06, 14, 15). Acceptance: docs/phase-4-status.md, 4.3."""

import dataclasses
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from heloyu.modules.matching.engine import availability
from heloyu.modules.matching.engine.explain import group_facts, shared_facts
from heloyu.modules.matching.engine.filters import REASONS, eligible, helps, why_not
from heloyu.modules.matching.engine.person import Lang, Person
from heloyu.modules.matching.engine.rank import rank, wait_bonus
from heloyu.modules.matching.engine.rules import BASELINE, PRACTICAL, VERSION
from heloyu.modules.matching.engine.scoring import score
from tests.support.seed import seeded_random

EN, AR, FR = (
    Lang(uuid.UUID(int=1), spoken_level="native"),
    Lang(uuid.UUID(int=2), spoken_level="native"),
    Lang(uuid.UUID(int=3), spoken_level="native"),
)
ARZ = Lang(uuid.UUID(int=4), parent_id=AR.id, spoken_level="c2")  # Egyptian Arabic, a dialect of Arabic
APC = Lang(uuid.UUID(int=5), parent_id=AR.id, spoken_level="c2")  # Levantine Arabic
NOW = datetime(2027, 3, 1, 12, tzinfo=UTC)
ON = NOW.date()


def person(n: int, **overrides: object) -> Person:
    """An English speaker learning Arabic, by default."""
    base = Person(
        id=uuid.UUID(int=1000 + n),
        target=AR,
        target_level="a2",
        target_open=True,
        spoken=frozenset({EN}),
        modes=frozenset({"text", "voice"}),
        formats=frozenset({"partner", "circle"}),
        free_formats=frozenset({"partner", "circle"}),
        timezone="Europe/Dublin",
        usually_free=frozenset({"evenings"}),
    )
    return dataclasses.replace(base, **overrides)  # type: ignore[arg-type]


def arabic_speaker(n: int, **overrides: object) -> Person:
    defaults: dict[str, object] = {"target": EN, "spoken": frozenset({AR}), "timezone": "Africa/Cairo"}
    return person(n, **{**defaults, **overrides})


A = person(1)
B = arabic_speaker(2)


# --- hard filters, both ways ------------------------------------------------------------------------
def test_a_complementary_pair_may_meet_both_ways() -> None:
    assert why_not(A, B) is None
    assert why_not(B, A) is None


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"ready": False}, "not_ready"),
        ({"fictional": True}, "fictional"),
        ({"paused": True}, "paused"),
        ({"target_open": False}, "language_closed"),
        ({"spoken": frozenset({FR})}, "language"),
        ({"formats": frozenset({"circle"})}, "format"),
        ({"free_formats": frozenset({"circle"})}, "capacity"),
        ({"modes": frozenset({"video"})}, "mode"),
        ({"comfortable_with": "women"}, "comfort"),
        ({"scope": "country", "home_country": "IE"}, "scope"),
        ({"scope": "campus", "campus": uuid.UUID(int=77)}, "scope"),
    ],
)
def test_each_hard_filter_holds_in_both_directions(change: dict[str, object], reason: str) -> None:
    changed = dataclasses.replace(B, **change)  # type: ignore[arg-type]
    assert why_not(A, changed) == reason
    assert why_not(changed, A) == reason
    assert reason in REASONS


def test_exclusions_hold_whichever_side_holds_them() -> None:
    blocked_by_a = dataclasses.replace(A, excluded=frozenset({B.id}))
    assert why_not(blocked_by_a, B) == "excluded"
    assert why_not(B, blocked_by_a) == "excluded"


def test_nobody_meets_themselves() -> None:
    assert why_not(A, A) == "self"


def test_women_only_needs_a_stated_gender_and_is_checked_for_both() -> None:
    lina = dataclasses.replace(A, comfortable_with="women", gender="woman")
    assert why_not(lina, dataclasses.replace(B, gender="woman")) is None
    assert why_not(lina, dataclasses.replace(B, gender="man")) == "comfort"
    assert why_not(lina, dataclasses.replace(B, gender=None)) == "comfort"  # unknown never counts as a woman
    # Her own choice is respected by the other side too: a "men only" person is never offered to her.
    assert why_not(lina, dataclasses.replace(B, gender="woman", comfortable_with="men")) == "comfort"


def test_scope_is_the_persons_own_and_never_broadened() -> None:
    uni = uuid.UUID(int=9)
    campus_a = dataclasses.replace(A, scope="campus", campus=uni)
    assert why_not(campus_a, dataclasses.replace(B, campus=uni)) is None
    assert why_not(campus_a, B) == "scope"
    lapsed = dataclasses.replace(A, scope="campus", campus=None)  # a membership that ended
    assert why_not(lapsed, dataclasses.replace(B, campus=uni)) == "scope"
    country_a = dataclasses.replace(A, scope="country", home_country="EG")
    assert why_not(country_a, dataclasses.replace(B, home_country="EG")) is None
    assert (
        why_not(dataclasses.replace(A, scope="country"), dataclasses.replace(B, home_country=None)) == "scope"
    )


def test_partners_must_each_help_the_other() -> None:
    both_learn_arabic = person(3)
    assert why_not(A, both_learn_arabic) == "language"


def test_a_related_dialect_helps_less_than_the_exact_language() -> None:
    egyptian = arabic_speaker(4, spoken=frozenset({ARZ}))
    assert helps(B, A) == 1.0
    assert helps(egyptian, A) == 0.6
    assert eligible(A, egyptian)
    assert score(A, B, "partner", ON).total > score(A, egyptian, "partner", ON).total
    assert shared_facts(A, egyptian)[0].kind == "related_dialect"
    # A dialect learner is never given another dialect, nor the parent language (brief §2.5).
    learns_egyptian = person(5, target=ARZ)
    assert helps(arabic_speaker(6, spoken=frozenset({APC})), learns_egyptian) == 0.0
    assert helps(arabic_speaker(9, spoken=frozenset({AR})), learns_egyptian) == 0.0
    assert helps(arabic_speaker(10, spoken=frozenset({ARZ})), learns_egyptian) == 1.0
    assert (
        why_not(dataclasses.replace(learns_egyptian), arabic_speaker(11, spoken=frozenset({APC})))
        == "language"
    )


def test_circles_allow_reciprocal_targets_or_identical_targets() -> None:
    other_learner = person(7)
    assert why_not(A, other_learner, "circle") is None
    assert why_not(A, B, "circle") is None
    dialect_learner = person(8, target=ARZ)
    assert why_not(A, dialect_learner, "circle") == "language"  # never mixed into an Arabic circle
    assert why_not(dialect_learner, person(12, target=ARZ), "circle") is None


# --- scoring -------------------------------------------------------------------------------------
def test_the_baseline_weights_are_mat_06_and_versioned() -> None:
    assert BASELINE.as_dict() == {
        "language": 30,
        "level": 20,
        "interests": 20,
        "availability": 5,
        "commitment": 10,
        "communication": 15,
    }
    assert sum(BASELINE.as_dict().values()) == 100
    assert sum(PRACTICAL.as_dict().values()) == 100
    assert VERSION.startswith("rules-")


def test_scores_are_symmetric_and_bounded() -> None:
    rich_a = dataclasses.replace(
        A, interests=frozenset({"films", "food"}), frequency="weekly", talk_style="listener"
    )
    rich_b = dataclasses.replace(B, interests=frozenset({"films"}), frequency="daily", talk_style="talker")
    one, other = score(rich_a, rich_b, "partner", ON), score(rich_b, rich_a, "partner", ON)
    assert one.total == other.total
    assert 0 <= one.total <= 100


def test_a_missing_or_not_sure_answer_is_neither_a_penalty_nor_a_bonus() -> None:
    full_a = dataclasses.replace(A, frequency="weekly", talk_style="listener")
    full_b = dataclasses.replace(B, frequency="weekly", talk_style="talker")
    with_known = score(full_a, full_b, "partner", ON)
    unknown_b = dataclasses.replace(full_b, frequency=None, talk_style=None)
    without = score(full_a, unknown_b, "partner", ON)
    assert without.parts["commitment"] is None
    assert without.parts["communication"] is None
    # Leaving the answer out changes nothing else: the remaining components decide, rescaled.
    known_parts = {k: v for k, v in without.parts.items() if v is not None}
    weights = BASELINE.as_dict()
    expected = (
        100 * sum(weights[k] * v for k, v in known_parts.items()) / sum(weights[k] for k in known_parts)
    )
    assert without.total == round(expected, 4)
    # A perfect known answer still beats not saying; a poor one is worse than not saying.
    poor_b = dataclasses.replace(full_b, frequency="daily", talk_style="listener")
    assert with_known.total > without.total > score(full_a, poor_b, "partner", ON).total


def test_unknown_level_scores_neutral() -> None:
    assert score(A, dataclasses.replace(B, target_level="unknown"), "partner", ON).parts["level"] is None


def test_closer_levels_score_higher() -> None:
    near = score(A, dataclasses.replace(B, target_level="a2"), "partner", ON).parts["level"]
    far = score(A, dataclasses.replace(B, target_level="c2"), "partner", ON).parts["level"]
    assert near == 1.0
    assert far is not None
    assert far < 0.5


def test_ai_suggestions_count_only_when_both_have_them() -> None:
    with_topics = dataclasses.replace(A, topics=frozenset({"food"}))
    assert score(with_topics, B, "partner", ON).parts["interests"] is None
    both = dataclasses.replace(B, topics=frozenset({"food"}))
    assert score(with_topics, both, "partner", ON).parts["interests"] == 1.0


def test_partner_wishes_and_talk_styles_count_with_communication() -> None:
    wants_listener = dataclasses.replace(A, partner_preferences=frozenset({"good_listener", "patient"}))
    listener = dataclasses.replace(B, talk_style="listener")
    talker = dataclasses.replace(B, talk_style="talker")
    assert score(wants_listener, listener, "partner", ON).parts["communication"] == 1.0
    assert score(wants_listener, talker, "partner", ON).parts["communication"] == 0.0


# --- availability with real time zones and daylight saving --------------------------------------------
def test_evenings_in_dublin_and_cairo_overlap_partly() -> None:
    share = availability.overlap(A.usually_free, "Europe/Dublin", B.usually_free, "Africa/Cairo", ON)
    assert share is not None
    assert 0 < share < 1


def test_daylight_saving_changes_the_overlap_when_only_one_side_changes_clocks() -> None:
    # Dublin moves its clocks on 28 March 2027; Tokyo never does.
    before = availability.overlap(
        frozenset({"evenings"}), "Europe/Dublin", frozenset({"mornings"}), "Asia/Tokyo", date(2027, 3, 15)
    )
    after = availability.overlap(
        frozenset({"evenings"}), "Europe/Dublin", frozenset({"mornings"}), "Asia/Tokyo", date(2027, 4, 5)
    )
    assert before != after


def test_the_week_with_the_clock_change_still_counts_every_hour_once() -> None:
    hours = availability.utc_hours(
        frozenset({"mornings", "afternoons", "evenings"}), "Europe/Dublin", date(2027, 3, 25)
    )
    assert len(hours) == 7 * 17 or len(hours) == 7 * 17 - 1  # the spring-forward hour may not exist


def test_night_shift_mornings_meet_far_away_evenings() -> None:
    nurse = frozenset({"mornings"})
    share = availability.overlap(nurse, "Pacific/Auckland", frozenset({"evenings"}), "Europe/Dublin", ON)
    assert share is not None
    assert share > 0


def test_no_answer_or_an_unknown_zone_never_means_always_free() -> None:
    assert availability.overlap(frozenset(), "UTC", frozenset({"evenings"}), "UTC", ON) is None
    weird = availability.utc_hours(frozenset({"evenings"}), "Not/AZone", ON)
    assert weird == availability.utc_hours(frozenset({"evenings"}), "UTC", ON)


# --- ranking --------------------------------------------------------------------------------------
def test_results_are_reproducible_whatever_the_input_order() -> None:
    pool = [
        arabic_speaker(
            10 + n, interests=frozenset(seeded_random(n).sample(["films", "food", "music", "books"], 2))
        )
        for n in range(30)
    ]
    expected = rank(A, pool, "partner", NOW)
    for seed in range(5):
        shuffled = pool[:]
        seeded_random(seed).shuffle(shuffled)
        assert rank(A, shuffled, "partner", NOW) == expected


def test_ties_go_to_the_longest_waiting_then_a_stable_id() -> None:
    long_wait = arabic_speaker(21, waiting_since=NOW - timedelta(hours=6))
    short_wait = arabic_speaker(22, waiting_since=NOW - timedelta(hours=1))
    no_wait_low = arabic_speaker(23)
    no_wait_high = arabic_speaker(24)
    order = [item.id for item in rank(A, [no_wait_high, short_wait, no_wait_low, long_wait], "partner", NOW)]
    assert order == [long_wait.id, short_wait.id, no_wait_low.id, no_wait_high.id]


def test_waiting_raises_priority_slowly_and_never_bypasses_a_filter() -> None:
    assert wait_bonus(None, NOW) == 0
    assert wait_bonus(NOW - timedelta(days=7), NOW) == 1.5
    assert wait_bonus(NOW - timedelta(days=60), NOW) == 3.0  # capped
    assert wait_bonus(NOW + timedelta(days=1), NOW) == 0  # a clock in the future gives nothing
    waited_forever = arabic_speaker(30, waiting_since=NOW - timedelta(days=400), modes=frozenset({"video"}))
    assert rank(A, [waited_forever], "partner", NOW) == []


def test_only_eligible_people_are_ranked_and_the_list_is_bounded() -> None:
    pool = [arabic_speaker(40 + n) for n in range(80)] + [person(200), dataclasses.replace(B, id=A.id)]
    ranked = rank(A, pool, "partner", NOW, limit=50)
    assert len(ranked) == 50
    assert A.id not in {item.id for item in ranked}


def test_an_alternative_weighting_can_change_the_order() -> None:
    """Baseline: level counts 20 and availability 5; PRACTICAL: 15 and 25. A same-level partner with
    half the hours in common wins under the baseline, a far-level one with every hour in common under
    PRACTICAL. Dublin mornings are 06-12 UTC on 1 March; Moscow mornings are 03-09 UTC."""
    a = dataclasses.replace(A, target_level="a2", usually_free=frozenset({"mornings"}))
    same_level = arabic_speaker(
        52, target_level="a2", usually_free=frozenset({"mornings"}), timezone="Europe/Moscow"
    )
    same_hours = arabic_speaker(
        51, target_level="c1", usually_free=frozenset({"mornings"}), timezone="Europe/Dublin"
    )
    assert score(a, same_level, "partner", ON).parts["availability"] == 0.5
    baseline = [item.id for item in rank(a, [same_hours, same_level], "partner", NOW, BASELINE)]
    practical = [item.id for item in rank(a, [same_hours, same_level], "partner", NOW, PRACTICAL)]
    assert baseline == [same_level.id, same_hours.id]
    assert practical == [same_hours.id, same_level.id]


# --- explanations -----------------------------------------------------------------------------------
def test_explanations_use_shared_facts_only() -> None:
    a = dataclasses.replace(
        A,
        interests=frozenset({"philosophy", "films", "food", "music"}),
        topics=frozenset({"history"}),
        talk_style="listener",
        frequency="weekly",
        partner_preferences=frozenset({"patient"}),
    )
    b = dataclasses.replace(
        B,
        interests=frozenset({"philosophy", "films", "food", "music"}),
        topics=frozenset({"history"}),
        talk_style="listener",
        frequency="weekly",
    )
    facts = shared_facts(a, b)
    assert facts[0].kind == "each_others_language"
    assert [fact.value for fact in facts if fact.kind == "interest"] == [
        "films",
        "food",
        "music",
    ]  # at most 3
    assert {fact.kind for fact in facts} <= {"each_others_language", "interest", "mode", "time"}
    values = {fact.value for fact in facts}
    for private in ("history", "listener", "weekly", "patient"):  # AI tags and private answers
        assert private not in values
    assert shared_facts(a, b) == shared_facts(a, b)


def test_circle_explanations_name_the_shared_language() -> None:
    facts = shared_facts(A, person(60, interests=frozenset({"food"})), "circle")
    assert facts[0].kind == "same_language"


def test_an_unknown_scope_never_matches() -> None:
    assert why_not(dataclasses.replace(A, scope="galaxy"), B) == "scope"


def test_a_test_person_meets_only_the_account_it_was_made_for() -> None:
    """4.8: local test people. Without `test_for` (always so in production) they meet nobody."""
    made_for_a = dataclasses.replace(B, fictional=True, test_for=A.id)
    assert why_not(A, made_for_a) is None
    assert why_not(made_for_a, A) is None
    someone_else = dataclasses.replace(A, id=uuid.UUID(int=4242))
    assert why_not(someone_else, made_for_a) == "fictional"
    unowned = dataclasses.replace(B, fictional=True, test_for=None)
    assert why_not(A, unowned) == "fictional"
    # Two test people never become partners, even for the same account.
    twin = dataclasses.replace(A, id=uuid.UUID(int=4343), fictional=True, test_for=A.id)
    assert why_not(twin, made_for_a) == "fictional"


def test_group_facts_are_the_language_and_up_to_three_interests_everyone_chose() -> None:
    facts = group_facts(
        [
            frozenset({"food", "music", "books", "films", "travel"}),
            frozenset({"food", "music", "books", "films", "travel", "history"}),
            frozenset({"travel", "music", "food", "films", "books"}),
        ]
    )
    assert [(fact.kind, fact.value) for fact in facts] == [
        ("same_language", None),
        ("interest", "books"),
        ("interest", "films"),
        ("interest", "food"),
    ]
    assert [(f.kind, f.value) for f in group_facts([frozenset({"food"}), frozenset({"music"})])] == [
        ("same_language", None)
    ]
    assert [(f.kind, f.value) for f in group_facts([])] == [("same_language", None)]


@pytest.mark.parametrize(
    "level", [None, "unknown", "not_advanced", "beginner", "a1", "a2", "b1", "b2", "c1", "c2", "native"]
)
def test_spoken_level_required_for_each_helper(level: str | None) -> None:
    advanced = level in {"native", "c1", "c2"}
    for speaker, learner, language in [(A, B, EN), (B, A, AR), (B, A, ARZ)]:
        changed = dataclasses.replace(
            speaker, spoken=frozenset({dataclasses.replace(language, spoken_level=level)})
        )
        assert helps(changed, learner) == ((0.6 if language == ARZ else 1.0) if advanced else 0.0)
        assert eligible(changed, learner) == advanced
        assert eligible(learner, changed) == advanced
    assert eligible(dataclasses.replace(A, spoken=frozenset()), person(12), "circle")


@pytest.mark.parametrize(
    ("scope", "same", "expected"),
    [
        ("world", False, True),
        ("country", False, True),
        ("campus", False, False),
        ("campus", True, True),
        ("students", False, True),
        ("students", True, True),
    ],
)
def test_students_intersect_both_scopes(scope: str, same: bool, expected: bool) -> None:
    a = dataclasses.replace(A, scope="students", campus=uuid.UUID(int=90), home_country="IE")
    b = dataclasses.replace(B, scope=scope, campus=a.campus if same else uuid.UUID(int=91), home_country="IE")
    for x, y in [(a, b), (b, a)]:
        assert (why_not(x, y) is None) == expected
        assert why_not(dataclasses.replace(x, campus=None), y) == "scope"
        assert why_not(x, dataclasses.replace(y, campus=None)) == "scope"
    assert why_not(a, dataclasses.replace(b, scope="country", home_country="EG")) == "scope"
