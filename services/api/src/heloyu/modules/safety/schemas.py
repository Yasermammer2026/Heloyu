import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from heloyu.modules.safety.models import (
    AppealStatus,
    CaseStatus,
    ReportCategory,
    SupportStatus,
    SupportTopic,
)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class BlockIn(Strict):
    user_id: uuid.UUID


class BlockedPersonOut(BaseModel):
    user_id: uuid.UUID
    display_name: str | None
    blocked_at: datetime


ReportContext = Literal["profile", "introduction", "room", "hello"]


class ReportIn(Strict):
    """`context` says where the reporter met them. A room or introduction must be one both are (or were)
    in; "hello" points at their hello as evidence and needs the room or introduction where it was seen."""

    user_id: uuid.UUID
    category: ReportCategory
    details: str | None = Field(default=None, max_length=1000)
    also_block: bool = False
    context: ReportContext = "profile"
    room_id: uuid.UUID | None = None
    introduction_id: uuid.UUID | None = None


ReportStatus = Literal["received", "reviewing", "closed"]


class MyReportOut(BaseModel):
    """What the reporter may know: their own report and a coarse status, never the outcome for the other
    person (resolution is communicated only where safe)."""

    id: uuid.UUID
    category: ReportCategory
    created_at: datetime
    status: ReportStatus


def report_status(case_status: CaseStatus) -> ReportStatus:
    if case_status == CaseStatus.OPEN:
        return "received"
    if case_status == CaseStatus.IN_REVIEW:
        return "reviewing"
    return "closed"


class AppealIn(Strict):
    message: str = Field(min_length=1, max_length=2000)


class AppealOut(BaseModel):
    status: AppealStatus
    created_at: datetime
    decided_at: datetime | None
    decision_note: str | None


class RestrictionOut(BaseModel):
    reason: ReportCategory
    message: str | None
    starts_at: datetime
    ends_at: datetime | None
    appeal: AppealOut | None


class MyRestrictionOut(BaseModel):
    restriction: RestrictionOut | None


class SupportIn(Strict):
    topic: SupportTopic
    message: str = Field(min_length=1, max_length=2000)


class SupportOut(BaseModel):
    id: uuid.UUID
    topic: SupportTopic
    status: SupportStatus
    created_at: datetime


class FictionalPersonOut(BaseModel):
    user_id: uuid.UUID
    display_name: str
