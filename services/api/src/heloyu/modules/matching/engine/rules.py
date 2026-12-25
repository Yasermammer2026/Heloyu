"""Versioned ranking rules. MAT-06's weights are a baseline hypothesis (proposed), never called final.

Goals count with interests, and talk style and partner wishes with communication, so the approved six
weights stay unchanged. Bump VERSION whenever any number here changes: cached rankings carry it.
"""

from dataclasses import dataclass

VERSION = "rules-2026-12-i"


@dataclass(frozen=True)
class Weights:
    language: float = 30
    level: float = 20
    interests: float = 20
    availability: float = 5
    commitment: float = 10
    communication: float = 15

    def as_dict(self) -> dict[str, float]:
        return {
            "language": self.language,
            "level": self.level,
            "interests": self.interests,
            "availability": self.availability,
            "commitment": self.commitment,
            "communication": self.communication,
        }


BASELINE = Weights()
PREVIOUS = Weights(interests=15, availability=15, communication=10)
# The alternative the simulator compares against (brief 4.3): availability and interests count more.
PRACTICAL = Weights(language=25, level=15, interests=20, availability=25, commitment=10, communication=5)

# A dialect of the same family helps, but less than the exact language, and is labelled as such.
EXACT_LANGUAGE = 1.0
RELATED_LANGUAGE = 0.6

# Waiting raises priority slowly: up to WAIT_BONUS_MAX points after WAIT_BONUS_DAYS. Filters never move.
WAIT_BONUS_MAX = 3.0
WAIT_BONUS_DAYS = 14

LEVEL_ORDER = ("beginner", "a1", "a2", "b1", "b2", "c1", "c2")  # "unknown" scores neutral

# Circles (4.5, proposed): levels at most this many steps apart (an unknown level fits anyone), three
# people to open, five at most, and a "strong speaker" (preferred, never required) from this level up.
CIRCLE_LEVEL_SPREAD = 2
CIRCLE_OPENS_AT = 3
CIRCLE_CAPACITY = 5
HELP_LEVELS = frozenset({"native", "c1", "c2"})
STRONG_LEVELS = frozenset({"c1", "c2"})
FREQUENCY_ORDER = ("weekly", "few_times_a_week", "daily")

# Talk styles that suit each other: a listener and a talker best, "balanced" fits anyone.
TALK_STYLE = {
    frozenset({"listener", "talker"}): 1.0,
    frozenset({"balanced"}): 0.9,
    frozenset({"balanced", "listener"}): 0.8,
    frozenset({"balanced", "talker"}): 0.8,
    frozenset({"listener"}): 0.6,
    frozenset({"talker"}): 0.5,
}

# A partner wish, and the other person's signals that satisfy it. Wishes with no signal are skipped.
WISH_SIGNALS: dict[str, frozenset[str]] = {
    "good_listener": frozenset({"listener"}),
    "talkative": frozenset({"talker", "lively"}),
    "humorous": frozenset({"humorous"}),
    "relaxed": frozenset({"slow_paced"}),
    "structured": frozenset({"structured"}),
}

# Local windows behind "usually free" (hours, local time). Weekends are Saturday and Sunday daytime.
WINDOWS = {"mornings": (6, 12), "afternoons": (12, 17), "evenings": (17, 23)}
WEEKEND_HOURS = (9, 21)
