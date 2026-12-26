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
    page: dict[str, str] | None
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


# --- matching overview and pause switches (Phase 4.7) ------------------------------------------------
SwitchName = Literal["ai_profile", "matching"]


class GroupCountOut(BaseModel):
    key: str
    count: int | None = Field(description="Null when 1 to 4 people: small groups are hidden.")


class FormatQueueOut(BaseModel):
    format: Literal["partner", "circle"]
    waiting: int | None = Field(description="People waiting; null when 1 to 4.")
    paused: int | None = Field(
        description="People who paused (or were paused after two expiries); null when 1 to 4."
    )
    median_wait_hours: float | None = Field(description="Only with at least five people waiting.")
    p90_wait_hours: float | None = Field(description="Only with at least five people waiting.")


class CirclesOut(BaseModel):
    open: int | None
    full: int | None
    seats_filled: int | None
    seats_total: int | None = Field(description="Shown only when the seats filled are shown.")


class AiUsageOut(BaseModel):
    provider: Literal["off", "fake", "openai"]
    paused: bool
    calls_today: int | None = Field(description="Provider calls today (UTC); null if Redis is unavailable.")
    daily_cap: int
    questions_today: int | None
    questions_cap: int
    pages_today: int | None
    pages_cap: int
    errors_today: int | None = Field(description="Failed attempts today (UTC); null if Redis is unavailable.")
    tokens_in_today: int | None
    tokens_out_today: int | None
    by_state: list[GroupCountOut] = Field(description="AI profile jobs by state.")


class SwitchOut(BaseModel):
    name: SwitchName
    paused: bool
    updated_at: datetime | None


class SwitchIn(BaseModel):
    paused: bool
    reason: str | None = Field(default=None, max_length=200, description="Kept in the audit log.")


class MatchingOverviewOut(BaseModel):
    generated_at: datetime
    matching_enabled: bool = Field(
        description="The server setting (on in development and test, off in production)."
    )
    queue: list[FormatQueueOut]
    introductions_7d: list[GroupCountOut] = Field(
        description="Introductions made in the last 7 days, as 'format.state'."
    )
    partners_open: int | None
    partners_on_break: int | None = Field(
        description="Open partner rooms where someone is taking a break (CIR-10)."
    )
    circles: CirclesOut
    ai: AiUsageOut
    switches: list[SwitchOut]
