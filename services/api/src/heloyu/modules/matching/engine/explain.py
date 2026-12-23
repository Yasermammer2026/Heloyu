"""Why two people were introduced, in facts both of them may see (MAT-06, MAT-15).

Only shared, non-private facts: the languages they can help each other with, interests both chose, modes
both use and times both are usually free. Never a score, a private answer (questions about you are only
for their owner) or anything AI-derived.
"""

from dataclasses import dataclass, field

from heloyu.modules.matching.engine.filters import helps
from heloyu.modules.matching.engine.person import Person
from heloyu.modules.matching.engine.rules import EXACT_LANGUAGE

MAX_INTERESTS = 3


@dataclass(frozen=True)
class Fact:
    kind: str  # each_others_language | related_dialect | same_language | interest | mode | time
    value: str | None = None
    extra: dict[str, str] = field(default_factory=dict)


def shared_facts(a: Person, b: Person, format: str = "partner") -> list[Fact]:
    facts: list[Fact] = []
    if format == "partner":
        exact = helps(a, b) == EXACT_LANGUAGE and helps(b, a) == EXACT_LANGUAGE
        facts.append(Fact("each_others_language" if exact else "related_dialect"))
    else:
        facts.append(Fact("same_language"))
    facts += [Fact("interest", code) for code in sorted(a.interests & b.interests)[:MAX_INTERESTS]]
    facts += [Fact("mode", mode) for mode in sorted(a.modes & b.modes)]
    facts += [Fact("time", time) for time in sorted(a.usually_free & b.usually_free)]
    return facts


def group_facts(interests: list[frozenset[str]]) -> list[Fact]:
    """A circle room (CIR-09): the language they all practise and up to three interests every one of them
    chose. Nothing else: no modes or times for a group."""
    shared = frozenset.intersection(*interests) if interests else frozenset()
    return [Fact("same_language")] + [Fact("interest", code) for code in sorted(shared)[:MAX_INTERESTS]]
