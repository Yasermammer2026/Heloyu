"""Reproducible ordering: score (with a slow waiting bonus), then waiting time, then a stable id."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime

from heloyu.modules.matching.engine.filters import why_not
from heloyu.modules.matching.engine.person import Person
from heloyu.modules.matching.engine.rules import BASELINE, WAIT_BONUS_DAYS, WAIT_BONUS_MAX, Weights
from heloyu.modules.matching.engine.scoring import score


@dataclass(frozen=True)
class Ranked:
    id: uuid.UUID
    score: float  # with the waiting bonus; internal only, never shown to anyone
    waited_seconds: int


def wait_bonus(waiting_since: datetime | None, now: datetime) -> float:
    if waiting_since is None:
        return 0.0
    days = max((now - waiting_since).total_seconds(), 0) / 86400
    return round(WAIT_BONUS_MAX * min(days, WAIT_BONUS_DAYS) / WAIT_BONUS_DAYS, 4)


def rank(
    person: Person,
    candidates: list[Person],
    format: str,
    now: datetime,
    weights: Weights = BASELINE,
    limit: int = 50,
) -> list[Ranked]:
    """Candidates that pass every hard filter both ways, best first. The input order never matters."""
    on: date = now.date()
    ranked = []
    for candidate in candidates:
        if why_not(person, candidate, format) is not None:
            continue
        total = score(person, candidate, format, on, weights).total + wait_bonus(candidate.waiting_since, now)
        waited = int((now - candidate.waiting_since).total_seconds()) if candidate.waiting_since else 0
        ranked.append(Ranked(candidate.id, round(total, 4), max(waited, 0)))
    partnered = (
        {candidate.id for candidate in candidates if candidate.partners} if format == "partner" else set()
    )
    ranked.sort(key=lambda item: (item.id in partnered, -item.score, -item.waited_seconds, str(item.id)))
    return ranked[:limit]
