"""Hard filters, checked in both directions (MAT-04). Nothing here is ever relaxed silently: a person who
wants more people widens their own choices (scope, format) themselves."""

from heloyu.modules.matching.engine.person import Lang, Person
from heloyu.modules.matching.engine.rules import (
    CIRCLE_LEVEL_SPREAD,
    EXACT_LANGUAGE,
    HELP_LEVELS,
    LEVEL_ORDER,
    RELATED_LANGUAGE,
)

# In this order, so the reason given for a pair is deterministic.
REASONS = (
    "self",
    "not_ready",
    "fictional",
    "paused",
    "excluded",
    "language_closed",
    "language",
    "level",
    "format",
    "capacity",
    "mode",
    "comfort",
    "scope",
)

COMFORT_GENDER = {"women": "woman", "men": "man"}


def helps(speaker: Person, learner: Person) -> float:
    """How well `speaker` can help `learner` with their target: 1 for the exact language; 0.6 when the
    learner learns a parent language (Arabic) and the speaker speaks one of its dialects (Egyptian);
    otherwise 0. A learner of a specific dialect is never given another one (brief §2.5)."""
    target = learner.target
    if any(spoken.id == target.id for spoken in speaker.spoken if spoken.spoken_level in HELP_LEVELS):
        return EXACT_LANGUAGE
    if any(_dialect_of(spoken, target) for spoken in speaker.spoken if spoken.spoken_level in HELP_LEVELS):
        return RELATED_LANGUAGE
    return 0.0


def _dialect_of(spoken: Lang, target: Lang) -> bool:
    return target.parent_id is None and spoken.parent_id == target.id


def levels_fit(a: Person, b: Person) -> bool:
    """For circles: target levels at most CIRCLE_LEVEL_SPREAD steps apart; an unknown level fits anyone."""
    if a.target_level not in LEVEL_ORDER or b.target_level not in LEVEL_ORDER:
        return True
    return abs(LEVEL_ORDER.index(a.target_level) - LEVEL_ORDER.index(b.target_level)) <= CIRCLE_LEVEL_SPREAD


def _comfortable(person: Person, other: Person) -> bool:
    wanted = COMFORT_GENDER.get(person.comfortable_with)
    return wanted is None or other.gender == wanted  # an unknown gender doesn't meet "women only"


def _in_scope(person: Person, other: Person) -> bool:
    if person.scope == "world":
        return True
    if person.scope == "country":
        return person.home_country is not None and person.home_country == other.home_country
    if person.scope == "students":
        return person.campus is not None and other.campus is not None
    if person.scope == "campus":  # a person whose membership ended is unavailable, never broadened
        return person.campus is not None and person.campus == other.campus
    return False


def _test_people_fit(a: Person, b: Person, format: str) -> bool:
    """Local test people (4.8) meet only the one account they were made for. Two of them may share a
    circle with it (the circle must include that account, checked in `circles`), never a partnership.
    Without `test_for` (always so in production) a fictional person meets nobody."""
    if not (a.fictional or b.fictional):
        return True
    if a.fictional and b.fictional:
        return format == "circle" and a.test_for is not None and a.test_for == b.test_for
    real, test = (b, a) if a.fictional else (a, b)
    return test.test_for is not None and test.test_for == real.id


def why_not(a: Person, b: Person, format: str = "partner") -> str | None:
    """The first hard filter the pair fails for this format, or None when they may be introduced."""
    if a.id == b.id:
        return "self"
    if not (a.ready and b.ready):
        return "not_ready"
    if not _test_people_fit(a, b, format):
        return "fictional"
    if a.paused or b.paused:
        return "paused"
    if b.id in a.excluded or a.id in b.excluded:
        return "excluded"
    if not (a.target_open and b.target_open):
        return "language_closed"
    if format == "partner":
        if a.id in b.partners or b.id in a.partners:
            return "excluded"
        if not (helps(b, a) and helps(a, b)):  # each can help the other (MAT-02, MAT-15)
            return "language"
    elif a.target.id != b.target.id:
        if any(
            not any(lang.id == learner.target.id for lang in speaker.spoken)
            for learner, speaker in ((a, b), (b, a))
        ):
            return "language"
    elif not levels_fit(a, b):
        return "level"
    if format not in a.formats or format not in b.formats:
        return "format"
    if format not in a.free_formats or format not in b.free_formats:
        return "capacity"
    if not a.modes & b.modes:
        return "mode"
    if not (_comfortable(a, b) and _comfortable(b, a)):
        return "comfort"
    if not (_in_scope(a, b) and _in_scope(b, a)):
        return "scope"
    return None


def eligible(a: Person, b: Person, format: str = "partner") -> bool:
    return why_not(a, b, format) is None
