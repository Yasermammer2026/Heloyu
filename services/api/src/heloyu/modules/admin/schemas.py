"""Staff-facing views. They carry account status and the minimum needed to act, never date of birth, gender,
profile lines or photos (approved RBAC matrix, 2026-12-19), and never who made a report."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from heloyu.modules.languages.models import MatchingStatus
from heloyu.modules.safety.models import CaseStatus, ReportCategory, SupportStatus
from heloyu.modules.universities.models import UniversityStatus


class CountOut(BaseModel):
    key: str
    count: int


class StatsOut(BaseModel):
    accounts: list[CountOut]  # by status, fictional development people excluded
    open_cases: int
    urgent_cases: int
    appeals_waiting: int
    support_open: int
    waitlist: list[CountOut]  # people waiting, by language code (largest first, 10 at most)
    universities_active: int
    memberships_active: int


class AdminRestrictionOut(BaseModel):
    id: uuid.UUID
    reason: ReportCategory
    message: str | None
    starts_at: datetime
    ends_at: datetime | None
    appeal: Literal["submitted", "upheld", "overturned"] | None


class AdminAccountOut(BaseModel):
    id: uuid.UUID
    email: str | None  # contact address, for support
    status: str
    language: str
    fictional: bool
    created_at: datetime
    onboarded_at: datetime | None
    restriction: AdminRestrictionOut | None
    active_cases: int


class CaseSummaryOut(BaseModel):
    id: uuid.UUID
    subject_id: uuid.UUID | None
    status: CaseStatus
    severity: str
    reports: int
    opened_at: datetime
    updated_at: datetime


class CaseReportOut(BaseModel):
    category: ReportCategory
    context: str
    details: str | None
    hello: str | None = Field(description="Evidence: their hello as it read when reported, if attached.")
    created_at: datetime


class CaseEventOut(BaseModel):
    kind: str
    from_status: str | None
    to_status: str | None
    actor_type: str
    note: str | None
    created_at: datetime


class CaseDetailOut(CaseSummaryOut):
    resolution: str | None
    reports_list: list[CaseReportOut]
    events: list[CaseEventOut]
    subject_status: str | None
    subject_restriction: AdminRestrictionOut | None


class CaseMoveIn(BaseModel):
    to: CaseStatus
    resolution: str | None = Field(default=None, max_length=1000)


class RestrictIn(BaseModel):
    reason: ReportCategory
    message: str | None = Field(default=None, max_length=500)
    days: int | None = Field(default=None, ge=1, le=365)  # None: until reviewed again
    case_id: uuid.UUID | None = None


class AppealAdminOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    restriction_id: uuid.UUID
    reason: ReportCategory
    message: str
    status: Literal["submitted", "upheld", "overturned"]
    created_at: datetime
    restricted_by_you: bool  # someone else must decide (the person is told so)


class AppealDecisionIn(BaseModel):
    outcome: Literal["upheld", "overturned"]
    note: str | None = Field(default=None, max_length=1000)


class SupportAdminOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    topic: str
    message: str
    status: SupportStatus
    language: str
    created_at: datetime


class SupportUpdateIn(BaseModel):
    status: SupportStatus


class LanguageAdminOut(BaseModel):
    code: str
    name: str
    native_name: str
    matching_status: MatchingStatus
    waiting: int
    told: int


class LanguageUpdateIn(BaseModel):
    matching_status: MatchingStatus


class InviteAdminOut(BaseModel):
    id: uuid.UUID
    slug: str
    label: str | None
    expires_at: datetime | None
    revoked_at: datetime | None
    attributions: int


class UniversityAdminOut(BaseModel):
    id: uuid.UUID
    name: str
    short_name: str
    city: str | None
    country: str
    status: UniversityStatus
    domains: list[str]
    invites: list[InviteAdminOut]
    members: int


class UniversityIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    short_name: str = Field(min_length=1, max_length=40)
    city: str | None = Field(default=None, max_length=80)
    country: str = Field(pattern=r"^[A-Za-z]{2}$")
    domains: list[str] = Field(min_length=1, max_length=10)


class UniversityUpdateIn(BaseModel):
    status: UniversityStatus


class InviteIn(BaseModel):
    label: str | None = Field(default=None, max_length=80)
    days: int | None = Field(default=None, ge=1, le=365)


class AuditEventOut(BaseModel):
    id: uuid.UUID
    occurred_at: datetime
    actor_type: str
    actor_id: uuid.UUID | None
    action: str
    subject_type: str | None
    subject_id: uuid.UUID | None
    details: dict[str, Any]
