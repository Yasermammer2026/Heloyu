import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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


class RoomOut(BaseModel):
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
    created_at: datetime
    joined_at: datetime


class RoomListItemOut(BaseModel):
    id: uuid.UUID
    kind: RoomKind
    member_count: int
    others: list[PersonOut]
    muted: bool
    created_at: datetime


class MuteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    muted: bool


class CloseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    close: bool
