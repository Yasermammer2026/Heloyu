"""Blocks, reports, moderation cases, restrictions, appeals and support requests (SAF-02, SAF-03, SAF-04)."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, updated_at, uuid_pk


def _values(kind: type[enum.StrEnum]) -> str:
    return ", ".join(f"'{member.value}'" for member in kind)


class ReportCategory(enum.StrEnum):
    """Community rules categories (SAF-01, SAF-03)."""

    HARASSMENT = "harassment"
    UNWANTED_SEXUAL = "unwanted_sexual"
    HATE = "hate"
    THREATS = "threats"
    SCAM = "scam"
    SPAM = "spam"
    IMPERSONATION = "impersonation"
    ABUSIVE_CONTENT = "abusive_content"
    MISUSE_OF_LEARNING = "misuse_of_learning"
    UNDERAGE = "underage"
    OTHER = "other"


class Severity(enum.StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class CaseStatus(enum.StrEnum):
    OPEN = "open"
    IN_REVIEW = "in_review"
    ACTIONED = "actioned"
    DISMISSED = "dismissed"
    CLOSED = "closed"


class AppealStatus(enum.StrEnum):
    SUBMITTED = "submitted"
    UPHELD = "upheld"  # the restriction stays
    OVERTURNED = "overturned"  # the restriction is lifted


class SupportTopic(enum.StrEnum):
    ACCOUNT = "account"
    SAFETY = "safety"
    PRIVACY = "privacy"
    TECHNICAL = "technical"
    OTHER = "other"


class SupportStatus(enum.StrEnum):
    OPEN = "open"
    ANSWERED = "answered"
    CLOSED = "closed"


ACTIVE_CASE = f"status IN ('{CaseStatus.OPEN}', '{CaseStatus.IN_REVIEW}')"


class Block(Base):
    """One person blocked another. Policy treats it as two-way; only the blocker can lift it."""

    __tablename__ = "blocks"
    __table_args__ = (CheckConstraint("blocker_id <> blocked_id", name="not_self"),)

    blocker_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    blocked_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    created_at: Mapped[datetime] = created_at()


class ModerationCase(Base):
    """Everything moderators know about one person's reported conduct, reviewed by a human."""

    __tablename__ = "moderation_cases"
    __table_args__ = (
        CheckConstraint(f"status IN ({_values(CaseStatus)})", name="status_known"),
        CheckConstraint(f"severity IN ({_values(Severity)})", name="severity_known"),
        CheckConstraint(
            f"(status = '{CaseStatus.CLOSED}') = (closed_at IS NOT NULL)", name="closed_has_closed_at"
        ),
        # New reports join the person's case under review; a decided case starts a new one.
        Index(
            "uq_moderation_cases_one_active", "subject_id", unique=True, postgresql_where=text(ACTIVE_CASE)
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    # Kept when the person deletes their account: the tombstone id holds no personal data.
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(String(16), default=CaseStatus.OPEN)
    severity: Mapped[str] = mapped_column(String(16))
    resolution: Mapped[str | None] = mapped_column(Text)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column()  # staff member (3.8)
    opened_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Report(Base):
    """One person's report about another. The reported person never learns who reported them."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(f"category IN ({_values(ReportCategory)})", name="category_known"),
        CheckConstraint("context IN ('profile', 'introduction', 'room', 'hello')", name="context_known"),
        CheckConstraint("char_length(hello_snapshot) <= 140", name="hello_snapshot_length"),
        CheckConstraint("reporter_id IS NULL OR reporter_id <> subject_id", name="not_self"),
        CheckConstraint("char_length(details) <= 1000", name="details_length"),
        Index("ix_reports_reporter_created", "reporter_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("moderation_cases.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(32))
    context: Mapped[str] = mapped_column(String(16), default="profile")
    details: Mapped[str | None] = mapped_column(Text)
    # Where the reporter met them (4.6). Only the place is kept, never anything else from it.
    room_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rooms.id", ondelete="SET NULL"))
    introduction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("introductions.id", ondelete="SET NULL")
    )
    # Evidence: the hello exactly as it read when reported, so a later edit can't hide it. Staff see it
    # only on the case (brief: "except the evidence attached to a report").
    page_snapshot: Mapped[str | None] = mapped_column(Text)
    hello_snapshot: Mapped[str | None] = mapped_column(String(140))
    created_at: Mapped[datetime] = created_at()


class CaseEvent(Base):
    """Append-only history of a case: reports, status changes, notes, restrictions, appeal decisions."""

    __tablename__ = "case_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("moderation_cases.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(32))
    from_status: Mapped[str | None] = mapped_column(String(16))
    to_status: Mapped[str | None] = mapped_column(String(16))
    actor_type: Mapped[str] = mapped_column(String(16))  # system | user | staff
    actor_id: Mapped[uuid.UUID | None] = mapped_column()
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()


class Restriction(Base):
    """A human-decided suspension. While active the person can only see it, appeal and contact support."""

    __tablename__ = "account_restrictions"
    __table_args__ = (
        CheckConstraint(f"reason IN ({_values(ReportCategory)})", name="reason_known"),
        CheckConstraint("ends_at IS NULL OR ends_at > starts_at", name="ends_after_start"),
        Index(
            "uq_account_restrictions_one_active",
            "user_id",
            unique=True,
            postgresql_where=text("lifted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    case_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("moderation_cases.id", ondelete="SET NULL"))
    reason: Mapped[str] = mapped_column(String(32))
    message: Mapped[str | None] = mapped_column(Text)  # what the person is told, in plain words
    previous_status: Mapped[str] = mapped_column(String(32))
    starts_at: Mapped[datetime] = created_at()
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column()  # staff member (3.8)
    lifted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lifted_by: Mapped[uuid.UUID | None] = mapped_column()
    lift_reason: Mapped[str | None] = mapped_column(String(32))  # expired | appeal | staff


class Appeal(Base):
    """One appeal per restriction, decided by a person other than the one who restricted (3.8)."""

    __tablename__ = "appeals"
    __table_args__ = (
        CheckConstraint(f"status IN ({_values(AppealStatus)})", name="status_known"),
        CheckConstraint("char_length(message) BETWEEN 1 AND 2000", name="message_length"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    restriction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("account_restrictions.id", ondelete="CASCADE"), unique=True
    )
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=AppealStatus.SUBMITTED)
    created_at: Mapped[datetime] = created_at()
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[uuid.UUID | None] = mapped_column()
    decision_note: Mapped[str | None] = mapped_column(Text)


class SupportRequest(Base):
    """A message to the Heloyu team. Answered by support staff (3.8)."""

    __tablename__ = "support_requests"
    __table_args__ = (
        CheckConstraint(f"topic IN ({_values(SupportTopic)})", name="topic_known"),
        CheckConstraint(f"status IN ({_values(SupportStatus)})", name="status_known"),
        CheckConstraint("char_length(message) BETWEEN 1 AND 2000", name="message_length"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    topic: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=SupportStatus.OPEN)
    language: Mapped[str] = mapped_column(String(8), default="en")
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
