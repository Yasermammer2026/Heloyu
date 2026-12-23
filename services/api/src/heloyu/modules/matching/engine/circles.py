"""Circles (4.5; MAT-03, MAT-15, CIR-02): who may open a circle together, and who may take a free seat.

Every pair must pass every hard filter for the "circle" format: the same exact target language, levels
that fit, both people's comfort and scope, no block or exclusion either way. A strong speaker is
preferred, never required. Pure functions, like the rest of the engine.
"""

import dataclasses
from collections.abc import Sequence
from itertools import combinations

from heloyu.modules.matching.engine.filters import why_not
from heloyu.modules.matching.engine.person import Person
from heloyu.modules.matching.engine.rules import CIRCLE_OPENS_AT, STRONG_LEVELS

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
    return None


def form(anchor: Person, ranked: Sequence[Person], size: int = CIRCLE_OPENS_AT) -> list[Person] | None:
    """The first group of `size` (the anchor and the best-ranked others) in which every pair fits,
    preferring one with a strong speaker. `ranked` is already best first and fits the anchor."""
    pool = [person for person in ranked[:SEARCH_WIDTH] if person.id != anchor.id]
    fallback: list[Person] | None = None
    for others in combinations(pool, size - 1):
        group = [anchor, *others]
        if why_not_together(group) is not None:
            continue
        if any(strong(person) for person in group):
            return group
        if fallback is None:
            fallback = group
    return fallback
