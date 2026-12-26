"""Who sees each profile line (ACC-10, DEC-02; V3 p. 27 "Tap the eye to choose who sees each line").

- Hidden: only the owner.
- Matches: the owner and people in an introduction or an accepted partnership/circle with them.
- Close: the owner and people the owner explicitly granted close access (per person, revocable).

A block overrides every tier both ways. Relationships arrive in Phase 4, so until then everyone but the
owner is a stranger and sees nothing ("Invisible until you're matched", V3 p. 7). Gender is never a
profile line: it exists only for the "Comfortable with" preference.

The photo has its own tier (Phase 4, brief §2.2), Hidden by default: photos uploaded before people were
asked stay Hidden until their owner chooses. It is not a text line, so it is not in `FIELDS`.
"""

import enum
import uuid
from datetime import date
from typing import Literal, Protocol


class Tier(enum.StrEnum):
    HIDDEN = "hidden"
    MATCHES = "matches"
    CLOSE = "close"


Field = Literal["home_country", "home_region", "days", "reason", "three_words", "age", "university"]
FIELDS: tuple[Field, ...] = (
    "home_country",
    "home_region",
    "days",
    "reason",
    "age",
    "three_words",
    "university",
)
DEFAULTS: dict[str, Tier] = {
    "home_country": Tier.HIDDEN,
    "home_region": Tier.MATCHES,
    "days": Tier.CLOSE,
    "reason": Tier.MATCHES,
    "age": Tier.HIDDEN,
    "three_words": Tier.MATCHES,
    "university": Tier.MATCHES,
    "photo": Tier.HIDDEN,
}
PHOTO = "photo"
# Everything that has a tier: the text lines and the photo.
SETTABLE: tuple[str, ...] = (*FIELDS, PHOTO)

Relationship = Literal["self", "close", "match", "none"]

# Which tiers each relationship may read.
_READS: dict[Relationship, frozenset[Tier]] = {
    "self": frozenset(Tier),
    "close": frozenset({Tier.MATCHES, Tier.CLOSE}),
    "match": frozenset({Tier.MATCHES}),
    "none": frozenset(),
}


class RelationshipProvider(Protocol):
    async def relationship(self, owner: uuid.UUID, viewer: uuid.UUID) -> Relationship: ...
    async def blocked(self, owner: uuid.UUID, viewer: uuid.UUID) -> bool: ...


class NoRelationshipsYet:
    """Phase 3: no introductions, partnerships or circles exist, so nobody but the owner sees a line."""

    async def relationship(self, owner: uuid.UUID, viewer: uuid.UUID) -> Relationship:
        return "self" if owner == viewer else "none"

    async def blocked(self, owner: uuid.UUID, viewer: uuid.UUID) -> bool:
        return False


def tier_of(tiers: dict[str, str], field: str) -> Tier:
    return Tier(tiers.get(field, DEFAULTS[field]))


def visible_lines(
    values: dict[str, str | None], tiers: dict[str, str], relationship: Relationship, *, blocked: bool = False
) -> dict[str, str]:
    """The lines a viewer may read: filled, and in a tier their relationship allows. Blocks hide all."""
    if blocked and relationship != "self":
        return {}
    readable = _READS[relationship]
    return {
        field: value for field in FIELDS if (value := values.get(field)) and tier_of(tiers, field) in readable
    }


def photo_visible(tiers: dict[str, str], relationship: Relationship, *, blocked: bool = False) -> bool:
    if blocked and relationship != "self":
        return False
    return tier_of(tiers, PHOTO) in _READS[relationship]


def age_on(birth: date, today: date) -> int:
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
