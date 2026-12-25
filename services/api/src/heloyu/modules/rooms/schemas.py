import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from heloyu.modules.introductions.schemas import FactOut
from heloyu.modules.languages.schemas import LanguageOut
from heloyu.modules.profiles.schemas import PersonOut

RoomKind = Literal["partner", "circle"]


class OpeningQuestionOut(BaseModel):
    id: str
    text: str


class LearningOut(BaseModel):
    code: str
    level: str | None


class RoomMemberOut(BaseModel):
    """A member as the viewer may see them. `me` marks the viewer's own entry."""

    me: bool
    person: PersonOut
    learning: LearningOut | None = Field(description="What this member is learning, and their level.")
    close: bool = Field(description="Whether the viewer has granted this member Close.")
    time_zone: str | None = Field(
        description="Their IANA zone, only when both of them chose to show their local time."
    )
    on_break: bool = Field(description="A partner room: this member is taking a break.")


class ContextMemberOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    learning: LearningOut | None = Field(description="Their target language and level.")


class RoomContextOut(BaseModel):
    """What a room's members share (CIR-09), for later features to build on (Phase 5 messages, Phase 6
    Spark cards). Computed from current data on every read; never stored. An explicit allowlist: never
    answers to the questions, "not sure" states, AI tags, scores, gender, country, university, time zone
    or a learning goal."""

    model_config = ConfigDict(extra="forbid")

    room_id: uuid.UUID
    kind: RoomKind
    circle_kind: str | None
    second_language_code: str | None
    language_code: str = Field(description="The room's language (a partner room: one of the two).")
    members: list[ContextMemberOut] = Field(
        description="Current members the viewer may see, viewer included."
    )
    shared_interests: list[str] = Field(description="Interest codes every one of those members chose.")
    facts: list[FactOut] = Field(
        description="Safe reasons they share: a partner room as its introduction explains it; a circle only "
        "the same language and shared interests."
    )


class RoomOut(BaseModel):
    ready: bool
    partner_ready: bool
    circle_kind: str | None
    second_language: LanguageOut | None
    opening_translations: dict[str, str]
    missing_language: str | None
    id: uuid.UUID
    kind: RoomKind
    language: LanguageOut = Field(
        description="The language a circle practises. A partner room is an exchange: one of the two, with "
        "each member's own in `learning`."
    )
    member_count: int
    capacity: int
    members: list[RoomMemberOut]
    opening_question: OpeningQuestionOut
    muted: bool
    on_break: bool = Field(description="A partner room: you are taking a break from it.")
    partner_on_break: bool = Field(description="A partner room: your partner is on a break.")
    created_at: datetime
    joined_at: datetime
    context: RoomContextOut


class RoomListItemOut(BaseModel):
    id: uuid.UUID
    kind: RoomKind
    member_count: int
    others: list[PersonOut]
    muted: bool
    on_break: bool = Field(description="A partner room: you are taking a break from it.")
    partner_on_break: bool = Field(description="A partner room: your partner is on a break.")
    created_at: datetime
    context: RoomContextOut


class MuteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    muted: bool


class BreakIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    on_break: bool
    withdraw: bool = False


class CloseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    close: bool
