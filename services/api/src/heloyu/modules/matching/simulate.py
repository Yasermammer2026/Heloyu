"""A seeded, synthetic population for tuning matching (brief 4.3). No database and no real people.

Each simulated day, new people arrive and the engine pairs whoever is waiting: longest waiting first,
each taking their best eligible candidate who is still free. The report gives the match rate, waiting
time and fairness across groups (Arabic and English learners, women-only comfort, night shifts, dialect
speakers) for the MAT-06 baseline and an alternative weighting. Neither is called final.

    uv run python -m heloyu.modules.matching.simulate --sizes 200,1000 --out report.md
"""

import argparse
import random
import statistics
import uuid
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from heloyu.modules.matching.engine.filters import why_not
from heloyu.modules.matching.engine.person import Lang, Person
from heloyu.modules.matching.engine.rank import rank
from heloyu.modules.matching.engine.rules import BASELINE, PRACTICAL, PREVIOUS, VERSION, Weights
from heloyu.modules.matching.engine.scoring import score

EN, AR = Lang(uuid.UUID(int=1)), Lang(uuid.UUID(int=2))
ARZ, APC = Lang(uuid.UUID(int=3), AR.id), Lang(uuid.UUID(int=4), AR.id)
INTERESTS = ("food", "family", "philosophy", "books", "music", "football", "films", "travel", "history")
LEVELS = ("beginner", "a1", "a2", "b1", "b2", "c1", "unknown")
START = datetime(2027, 1, 4, 9, tzinfo=UTC)


@dataclass(frozen=True)
class Simulated:
    person: Person
    groups: frozenset[str]
    arrived: int  # day


def population(size: int, seed: int) -> list[Simulated]:
    """Uneven supply: about 70% learn Arabic, 30% English; a share are women-only, night-shift or dialect."""
    rng = random.Random(seed)  # noqa: S311 - simulation, not cryptography
    people = []
    for n in range(size):
        learns_arabic = rng.random() < 0.7
        groups = {"learns_arabic" if learns_arabic else "learns_english"}
        if learns_arabic:
            target, spoken, zone = (
                AR,
                frozenset({EN}),
                rng.choice(("Europe/Dublin", "Europe/London", "America/New_York")),
            )
        else:
            dialect = rng.random() < 0.35
            spoken_lang = rng.choice((ARZ, APC)) if dialect else AR
            if dialect:
                groups.add("speaks_a_dialect")
            target, spoken, zone = (
                EN,
                frozenset({spoken_lang}),
                rng.choice(("Africa/Cairo", "Asia/Amman", "Asia/Dubai")),
            )
        gender = rng.choices(("woman", "man", None), weights=(48, 42, 10))[0]
        comfort = "women" if gender == "woman" and rng.random() < 0.3 else "anyone"
        if comfort == "women":
            groups.add("women_only")
        night = rng.random() < 0.1
        free = (
            frozenset({"mornings"})
            if night
            else frozenset(rng.sample(("mornings", "afternoons", "evenings", "weekends"), rng.randint(1, 3)))
        )
        if night:
            groups.add("night_shift")
        people.append(
            Simulated(
                Person(
                    id=uuid.UUID(int=10_000 + n),
                    target=target,
                    target_level=rng.choice(LEVELS),
                    target_open=True,
                    spoken=frozenset(
                        replace(
                            lang,
                            spoken_level=(
                                "native",
                                "c1",
                                "native",
                                "c2",
                                "native",
                                "native",
                                "native",
                                "native",
                                "native",
                                "b2",
                            )[n % 10],
                        )
                        for lang in spoken
                    ),
                    modes=frozenset(rng.sample(("text", "voice", "video"), rng.randint(1, 3))),
                    formats=frozenset({"partner"}),
                    free_formats=frozenset({"partner"}),
                    comfortable_with=comfort,
                    gender=gender,
                    timezone=zone,
                    usually_free=free,
                    frequency=rng.choice(("weekly", "few_times_a_week", "daily", None)),
                    talk_style=rng.choice(("listener", "balanced", "talker", None)),
                    interests=frozenset(rng.sample(INTERESTS, rng.randint(0, 4))),
                ),
                frozenset(groups),
                arrived=rng.randrange(0, 14),
            )
        )
    return people


@dataclass(frozen=True)
class Outcome:
    weights: str
    size: int
    matched: int
    waits: list[int]  # days, for those matched
    by_group: dict[str, tuple[int, int]]  # group -> (matched, total)
    mean_score: float  # baseline score of the pairs made, for comparing weightings fairly
    mean_overlap: float  # availability overlap of the pairs made


def run(people: list[Simulated], weights: Weights, name: str, days: int = 21) -> Outcome:
    waiting: dict[uuid.UUID, Simulated] = {}
    matched: dict[uuid.UUID, int] = {}
    pairs: list[tuple[Person, Person]] = []
    for day in range(days):
        now = START + timedelta(days=day)
        for item in people:
            if item.arrived == day:
                waiting[item.person.id] = item
        queue = sorted(waiting.values(), key=lambda item: (item.arrived, str(item.person.id)))
        for item in queue:
            if item.person.id not in waiting:
                continue
            me = replace(item.person, waiting_since=START + timedelta(days=item.arrived))
            others = [
                replace(other.person, waiting_since=START + timedelta(days=other.arrived))
                for other in waiting.values()
            ]
            best = rank(me, others, "partner", now, weights, limit=1)
            if not best:
                continue
            partner = waiting.pop(best[0].id)
            waiting.pop(me.id)
            matched[me.id] = day - item.arrived
            matched[partner.person.id] = day - partner.arrived
            pairs.append((item.person, partner.person))
    by_group: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for item in people:
        for group in item.groups | {"everyone"}:
            by_group[group][1] += 1
            by_group[group][0] += item.person.id in matched
    scores = [score(a, b, "partner", START.date(), BASELINE) for a, b in pairs]
    overlaps = [s.parts["availability"] for s in scores if s.parts["availability"] is not None]
    return Outcome(
        weights=name,
        size=len(people),
        matched=len(matched),
        waits=sorted(matched.values()),
        by_group={group: (counts[0], counts[1]) for group, counts in sorted(by_group.items())},
        mean_score=statistics.fmean(s.total for s in scores) if scores else 0.0,
        mean_overlap=statistics.fmean(overlaps) if overlaps else 0.0,
    )


def _never(people: list[Simulated]) -> dict[str, int]:
    """Why people had nobody at all: the first hard filter against everyone else, counted per person."""
    reasons: dict[str, int] = defaultdict(int)
    for item in people:
        if not any(why_not(item.person, other.person) is None for other in people):
            seen = [why_not(item.person, other.person) for other in people if other is not item]
            reasons[max(set(seen), key=seen.count) or "none"] += 1
    return dict(sorted(reasons.items()))


def report(sizes: list[int], seed: int) -> str:
    lines = [
        "# Matching simulation (synthetic)",
        "",
        f"Rules `{VERSION}`, seed {seed}, 21 simulated days, arrivals spread over the first 14.",
        "Generated by `python -m heloyu.modules.matching.simulate`. Synthetic people only: these numbers",
        "compare weightings and show who waits; they are not predictions, and no weights are final (MAT-06).",
        "",
    ]
    for size in sizes:
        people = population(size, seed)
        before = [
            replace(
                item,
                person=replace(
                    item.person,
                    spoken=frozenset(replace(lang, spoken_level="native") for lang in item.person.spoken),
                ),
            )
            for item in people
        ]
        outcomes = [
            run(before, BASELINE, "before proficiency filter"),
            run(people, BASELINE, "baseline (MAT-06)"),
            run(people, PREVIOUS, "previous"),
            run(people, PRACTICAL, "practical"),
        ]
        lines += [
            f"## {size} people",
            "",
            "| Weights | Matched | Median wait (days) | 90th percentile | Mean baseline score "
            "| Mean shared hours |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for outcome in outcomes:
            waits = outcome.waits or [0]
            p90 = waits[min(len(waits) - 1, int(0.9 * len(waits)))]
            lines.append(
                f"| {outcome.weights} | {outcome.matched}/{outcome.size} "
                f"({100 * outcome.matched / outcome.size:.0f}%) | {statistics.median(waits):.0f} | {p90} "
                f"| {outcome.mean_score:.1f} | {100 * outcome.mean_overlap:.0f}% |"
            )
        lines += [
            "",
            "Match rate by group (fairness):",
            "",
            "| Group | " + " | ".join(o.weights for o in outcomes) + " |",
            "| --- | " + " | ".join("---" for _ in outcomes) + " |",
        ]
        for group in outcomes[0].by_group:
            cells = []
            for outcome in outcomes:
                done, total = outcome.by_group[group]
                cells.append(f"{done}/{total} ({100 * done / total:.0f}%)" if total else "-")
            lines.append(f"| {group} | " + " | ".join(cells) + " |")
        never = _never(people)
        if never:
            lines += [
                "",
                "People with nobody eligible at all, by the filter that stopped most pairs: "
                + ", ".join(f"{k} {v}" for k, v in never.items())
                + ".",
            ]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", default="100,400,1000")
    parser.add_argument("--seed", type=int, default=20261222)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    text = report([int(size) for size in args.sizes.split(",")], args.seed)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()


def circle_trial(size: int, seed: int, exchange_first: bool, days: int = 21) -> tuple[int, float, int, int]:
    """Daily openings only. All offers are accepted, with no churn or later seat fills."""
    from heloyu.modules.matching.engine.circles import form

    people = population(size, seed)
    arrivals = {item.person.id: item.arrived for item in people}
    waiting: dict[uuid.UUID, Person] = {}
    waits = []
    backups = 0
    for day in range(days):
        now = START + timedelta(days=day)
        for item in people:
            if item.arrived == day:
                waiting[item.person.id] = replace(
                    item.person,
                    formats=frozenset({"circle"}),
                    free_formats=frozenset({"circle"}),
                    waiting_since=now,
                )
        for exchange in [True, False] if exchange_first else [False]:
            available = {
                key: p
                for key, p in waiting.items()
                if exchange
                or not exchange_first
                or day - arrivals[key] >= 7
                or not any(lang.id in (EN.id, AR.id) for lang in p.spoken)
            }
            for key in list(available):
                if key not in available:
                    continue
                anchor = available[key]
                if exchange and not any(p.target.id != anchor.target.id for p in available.values()):
                    break
                candidates = rank(anchor, list(available.values()), "circle", now)
                group = form(anchor, [available[c.id] for c in candidates], exchange=exchange)
                if group:
                    for member in group:
                        waiting.pop(member.id)
                        available.pop(member.id)
                        waits.append(day - arrivals[member.id])
                        backups += int(exchange_first and not exchange)
    return len(waits), round(sum(waits) / max(1, len(waits)), 2), backups, sum(w >= 7 for w in waits)


def uneven_partners(limit: int, days: int = 21) -> tuple[int, int, float, int]:
    """Two compatible cohorts. Everyone still eligible asks once each day and accepts."""
    left, right = range(200), range(200, 210)
    held: dict[int, set[int]] = {i: set() for i in [*left, *right]}
    waits = []
    for day in range(days):
        available = set(left)
        for seeker in sorted(right, key=lambda i: (bool(held[i]), i)):
            if len(held[seeker]) >= limit:
                continue
            candidates = [i for i in available if i not in held[seeker] and len(held[i]) < limit]
            if not candidates:
                continue
            partner = min(candidates, key=lambda i: (bool(held[i]), i))
            available.remove(partner)
            for a, b in ((partner, seeker), (seeker, partner)):
                if not held[a]:
                    waits.append(day)
                held[a].add(b)
    return (
        len(waits),
        sum(len(held[i]) for i in right),
        sum(waits) / max(1, len(waits)),
        len(held) - len(waits),
    )


def circle_supply(left: int, right: int, limit: int, delay: int) -> tuple[int, int, float, int]:
    """Two compatible cohorts arriving over a week. Everyone asks again the next day."""
    arrivals = {i: (i if i < left else i - left) % 7 for i in range(left + right)}
    seats: dict[int, set[int]] = defaultdict(set)
    backup: set[int] = set()
    exchanges: set[int] = set()
    first_wait = []
    groups = 0
    requested = arrivals.copy()
    for day in range(21):
        waiting = sorted(
            (i for i in arrivals if requested[i] <= day and len(seats[i]) < limit),
            key=lambda i: (bool(seats[i]), requested[i], i),
        )
        for exchange in (True, False):
            if not exchange:
                waiting = [i for i in waiting if day - requested[i] >= delay and i not in backup]
            for i in waiting.copy():
                if i not in waiting:
                    continue
                other = [j for j in waiting if j != i and ((j < left) != (i < left)) == exchange]
                if not other:
                    continue
                j = other[0]
                k = next(
                    (
                        k
                        for k in waiting
                        if k not in (i, j)
                        and (exchange or (k < left) == (i < left))
                        and not seats[i] & seats[j] & seats[k]
                    ),
                    None,
                )
                if k is None:
                    continue
                groups += 1
                for member in (i, j, k):
                    if not seats[member]:
                        first_wait.append(day - arrivals[member])
                    seats[member].add(groups)
                    (exchanges if exchange else backup).add(member)
                    waiting.remove(member)
                    requested[member] = day + 1
    return (
        len(first_wait),
        len(exchanges),
        round(statistics.mean(first_wait), 2) if first_wait else 0.0,
        sum(
            1
            for g in range(1, groups + 1)
            if any(g in seats[i] for i in range(left))
            and any(g in seats[i] for i in range(left, left + right))
        ),
    )


def university_trial(scope: str) -> int:
    """Count verified learners with at least one reciprocal candidate, before seat allocation."""
    people = []
    for n, (campus, arabic) in enumerate(
        [(1, True), (1, False), (2, True), (3, True), (4, True), (None, False)]
    ):
        people.append(
            Person(
                id=uuid.UUID(int=n + 1),
                campus=uuid.UUID(int=campus) if campus else None,
                scope=scope if campus else "world",
                target=AR if arabic else EN,
                target_level="a2",
                target_open=True,
                spoken=frozenset({replace(EN if arabic else AR, spoken_level="native")}),
                modes=frozenset({"text"}),
                formats=frozenset({"partner"}),
                free_formats=frozenset({"partner"}),
            )
        )
    return sum(
        1
        for person in people
        if person.campus and any(why_not(person, other, "partner") is None for other in people)
    )
