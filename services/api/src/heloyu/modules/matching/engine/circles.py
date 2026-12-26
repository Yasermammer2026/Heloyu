"""Pure exchange and same-language circle rules (CIR-11)."""

import dataclasses
import uuid
from collections.abc import Sequence
from itertools import combinations

from heloyu.modules.matching.engine.filters import why_not
from heloyu.modules.matching.engine.person import Person
from heloyu.modules.matching.engine.rules import CIRCLE_OPENS_AT, HELP_LEVELS, STRONG_LEVELS

SEARCH_WIDTH = 30  # candidates considered for the other seats of a new circle


def strong(person: Person) -> bool:
    return person.target_level in STRONG_LEVELS


def why_not_together(people: Sequence[Person]) -> str | None:
    """The first filter any pair fails, or None when all of them may open a circle together."""
    for a, b in combinations(people, 2):
        if reason := why_not(a, b, "circle"):
            return reason
    if not _owners_present(people, people):
        return "fictional"
    if people and all(p.circles for p in people) and frozenset.intersection(*(p.circles for p in people)):
        return "together"
    return _language_check(people)


def _language_check(people: Sequence[Person]) -> str | None:
    targets = {p.target.id for p in people}
    if len(targets) > 2:
        return "language"
    if len(targets) == 2:
        supported = {
            lang.id
            for p in people
            for lang in p.spoken
            if lang.id != p.target.id and lang.spoken_level in HELP_LEVELS
        }
        if not targets <= supported:
            return "help"
    return None


def _owners_present(test_people: Sequence[Person], group: Sequence[Person]) -> bool:
    """Every local test person in a circle sits with the account they were made for (4.8)."""
    ids = {person.id for person in group}
    return all(person.test_for in ids for person in test_people if person.fictional)


def why_not_joining(newcomer: Person, members: Sequence[Person]) -> str | None:
    """Whether `newcomer` may take a free seat beside every current member. The members' own seat is
    not counted against them: they already have it."""
    for member in members:
        seated = dataclasses.replace(member, free_formats=member.free_formats | {"circle"})
        if reason := why_not(newcomer, seated, "circle"):
            return reason
    if not _owners_present([newcomer], members):
        return "fictional"
    return _language_check([newcomer, *members])


def form(
    anchor: Person,
    ranked: Sequence[Person],
    size: int = CIRCLE_OPENS_AT,
    *,
    exchange: bool | None = None,
    avoided: frozenset[frozenset[uuid.UUID]] = frozenset(),
) -> list[Person] | None:
    """Search both sides in rank order, preferring balanced exchanges, then strong backups."""
    same = [p for p in ranked if p.id != anchor.id and p.target.id == anchor.target.id][:SEARCH_WIDTH]
    opposite = [p for p in ranked if p.target.id != anchor.target.id][:SEARCH_WIDTH]
    if exchange is not False and opposite:
        pool = [p for p in ranked if p in same or p in opposite]
        best = None
        imbalance = size
        for others in combinations(pool, size - 1):
            count = sum(p.target.id != anchor.target.id for p in others)
            delta = abs(size - 2 * count)
            if delta >= imbalance:
                continue
            group = [anchor, *others]
            if frozenset(p.id for p in group) not in avoided and why_not_together(group) is None:
                best, imbalance = group, delta
                if delta == size % 2:
                    break
        if best or exchange:
            return best
    if exchange:
        return None
    fallback = None
    for others in combinations(same, size - 1):
        group = [anchor, *others]
        if frozenset(p.id for p in group) not in avoided and why_not_together(group) is None:
            if any(strong(p) for p in group):
                return group
            fallback = fallback or group
    return fallback
