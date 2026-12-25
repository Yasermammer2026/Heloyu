import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from heloyu.modules.profiles.schemas import PersonOut

FormatName = Literal["partner", "circle"]
Action = Literal["start", "pause", "resume", "cancel"]
Suggestion = Literal["widen_scope", "other_format", "language_waitlist"]


class FactOut(BaseModel):
    """Why you were introduced, in facts both of you may see. Never a score or a private answer."""

    kind: str
    value: str | None


class IntroductionSummaryOut(BaseModel):
    id: uuid.UUID
    format: FormatName
    expires_at: datetime
    my_response: Literal["pending", "accepted", "declined"]


class RoomSummaryOut(BaseModel):
    id: uuid.UUID
    kind: FormatName
    joined_at: datetime
    on_break: bool = Field(description="You are taking a break from this partnership.")
    partner_on_break: bool = Field(description="Your partner is taking a break from it.")


class FormatStateOut(BaseModel):
    exchange_only: bool
    backup_available: bool
    format: FormatName
    chosen: bool = Field(description="Whether this format is in the person's preferences.")
    state: Literal["idle", "waiting", "paused", "matched"]
    paused_reason: Literal["self", "expired_twice"] | None
    waiting_since: datetime | None
    nobody_fits: bool = Field(
        description="Waiting, and nobody fits right now. True only when it is true; never a count."
    )
    suggestions: list[Suggestion]
    introduction: IntroductionSummaryOut | None
    room: RoomSummaryOut | None = Field(
        description="Your first room in this format (a partner: the first one not on a break), for apps "
        "that show one; `rooms` has all of them."
    )
    rooms: list[RoomSummaryOut] = Field(
        description="Every current room in this format: partners not on a break first, then the ones on a "
        "break, each oldest first.",
    )
    room_for_another: bool = Field(
        description="You may ask to meet someone new in this format now. A partner: no partnership without "
        "a break, and under the cap.",
    )
    at_cap: bool = Field(
        description="A partner: you have as many partners as Heloyu allows, breaks included."
    )


class MatchingOut(BaseModel):
    circle_limit: int
    partner_limit: int
    partner_cap: int
    available: bool = Field(description="Matching is switched on for this server and not paused by staff.")
    ready: bool = Field(description="Every question about you is answered (or 'Not sure yet').")
    formats: list[FormatStateOut]


class IntroductionOut(BaseModel):
    circle_kind: Literal["exchange", "same_language"] | None
    circle_languages: list[str]
    immediate_backup: bool
    """An introduction as one participant sees it. The other side's answer is never included: who said
    yes first stays private, and a "Not now" never says who or why."""

    id: uuid.UUID
    format: FormatName
    state: Literal["offered", "accepted", "declined", "expired", "cancelled"]
    my_response: Literal["pending", "accepted", "declined"]
    created_at: datetime
    expires_at: datetime
    facts: list[FactOut]
    people: list[PersonOut]
    room_id: uuid.UUID | None
    said_yes: int | None = Field(
        description="A forming circle only: how many said yes so far (never who). Null for partners."
    )
    size: int = Field(description="How many people this introduction is for.")
    seat: bool = Field(description="An invitation to a free seat in a circle that is already open.")
    circle_members: int | None = Field(description="A seat only: how many are in the circle now.")


class HelloIn(BaseModel):
    text: str | None = Field(
        max_length=1000, description="Up to 140 characters once tidied; empty removes it."
    )


class HelloOut(BaseModel):
    text: str | None


class EndPartnershipIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    room_id: uuid.UUID | None = Field(
        default=None, description="The partnership to end. Needed when you have more than one."
    )
