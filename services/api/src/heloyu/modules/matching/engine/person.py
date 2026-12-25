import uuid
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Lang:
    id: uuid.UUID
    parent_id: uuid.UUID | None = None
    spoken_level: str | None = None

    def family(self) -> uuid.UUID:
        """The language a dialect belongs to (Egyptian Arabic -> Arabic); a language is its own family."""
        return self.parent_id or self.id


@dataclass(frozen=True)
class Person:
    """Everything matching may use about one person, and nothing else (MAT-05: no messages, no chats).

    `excluded` holds everyone this person must never be offered: blocks either way, pairs in their
    cooldown and pairs that must never meet again. `free_formats` are the formats with spare capacity.
    """

    id: uuid.UUID
    target: Lang
    target_level: str
    target_open: bool
    spoken: frozenset[Lang]
    modes: frozenset[str]
    formats: frozenset[str]
    free_formats: frozenset[str]
    comfortable_with: str = "anyone"
    gender: str | None = None
    scope: str = "world"
    home_country: str | None = None
    campus: uuid.UUID | None = None  # the university of a current, verified membership
    timezone: str = "UTC"
    usually_free: frozenset[str] = frozenset()
    frequency: str | None = None
    talk_style: str | None = None
    interests: frozenset[str] = frozenset()
    motivations: frozenset[str] = frozenset()  # the answer, plus AI suggestions the person kept
    topics: frozenset[str] = frozenset()  # AI suggestions only (optional, removable)
    communication: frozenset[str] = frozenset()  # AI suggestions only
    partner_preferences: frozenset[str] = frozenset()  # AI suggestions only
    ready: bool = True  # active, adult, not restricted, every question final
    paused: bool = False
    fictional: bool = False  # never matched, except a local test person with its one owner (4.8)
    test_for: uuid.UUID | None = None  # the one real account a test person may meet (never in production)
    excluded: frozenset[uuid.UUID] = field(default_factory=frozenset)
    circles: frozenset[uuid.UUID] = field(default_factory=frozenset)
    partners: frozenset[uuid.UUID] = field(default_factory=frozenset)
    waiting_since: datetime | None = None
