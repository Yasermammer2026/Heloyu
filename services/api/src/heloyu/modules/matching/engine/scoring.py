"""Ranking with the versioned MAT-06 baseline. A component with nothing to compare (a missing or "not
sure yet" answer) is left out and the remaining weights are rescaled: never a penalty, never a bonus."""

from dataclasses import dataclass
from datetime import date

from heloyu.modules.matching.engine import availability
from heloyu.modules.matching.engine.filters import helps
from heloyu.modules.matching.engine.person import Person
from heloyu.modules.matching.engine.rules import (
    BASELINE,
    FREQUENCY_ORDER,
    LEVEL_ORDER,
    TALK_STYLE,
    WISH_SIGNALS,
    Weights,
)


@dataclass(frozen=True)
class Score:
    total: float  # 0-100, rounded so results are reproducible
    parts: dict[str, float | None]  # per component, 0-1; None means "nothing to compare"


def _mean(values: list[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def _overlap(a: frozenset[str], b: frozenset[str]) -> float | None:
    """Overlap coefficient: how much of the smaller set the other shares; None if either is empty."""
    if not a or not b:
        return None
    return len(a & b) / min(len(a), len(b))


def _ordered(order: tuple[str, ...], a: str | None, b: str | None) -> float | None:
    if a not in order or b not in order:
        return None
    return 1 - abs(order.index(a) - order.index(b)) / (len(order) - 1)


def language(a: Person, b: Person, format: str) -> float:
    if format == "partner":
        return (helps(b, a) + helps(a, b)) / 2
    return 1.0  # a circle only forms around one exact target language (filters)


def _wishes(person: Person, other: Person) -> float | None:
    """How many of `person`'s partner wishes that carry a signal the other person's signals meet."""
    signals = other.communication | ({other.talk_style} if other.talk_style else set())
    checked = [wish for wish in person.partner_preferences if wish in WISH_SIGNALS]
    if not checked:
        return None
    return sum(1 for wish in checked if WISH_SIGNALS[wish] & signals) / len(checked)


def communication(a: Person, b: Person) -> float | None:
    style = None
    if a.talk_style and b.talk_style:
        style = TALK_STYLE.get(frozenset({a.talk_style, b.talk_style}))
    return _mean([style, _wishes(a, b), _wishes(b, a), _overlap(a.communication, b.communication)])


def parts(a: Person, b: Person, format: str, on: date) -> dict[str, float | None]:
    return {
        "language": language(a, b, format),
        "level": _ordered(LEVEL_ORDER, a.target_level, b.target_level),
        "interests": _mean(
            [
                _overlap(a.interests, b.interests),
                _overlap(a.topics, b.topics),
                _overlap(a.motivations, b.motivations),
            ]
        ),
        "availability": availability.overlap(a.usually_free, a.timezone, b.usually_free, b.timezone, on),
        "commitment": _ordered(FREQUENCY_ORDER, a.frequency, b.frequency),
        "communication": communication(a, b),
    }


def score(a: Person, b: Person, format: str, on: date, weights: Weights = BASELINE) -> Score:
    """Symmetric: score(a, b) == score(b, a). Call only for pairs that passed the hard filters."""
    found = parts(a, b, format, on)
    weight = weights.as_dict()
    known = {name: value for name, value in found.items() if value is not None}
    total_weight = sum(weight[name] for name in known)
    total = (
        100 * sum(weight[name] * value for name, value in known.items()) / total_weight if total_weight else 0
    )
    return Score(total=round(total, 4), parts=found)
