import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, updated_at, uuid_pk

FORMATS = ("partner", "circle")


class MatchRequest(Base):
    """Someone asking to be introduced, per format (MAT-01). `waiting_since` survives "Not now" and
    expiry, so being requeued never costs anyone their place (MAT-07)."""

    __tablename__ = "match_requests"
    __table_args__ = (
        CheckConstraint("format IN ('partner', 'circle')", name="format_known"),
        CheckConstraint("state IN ('waiting', 'paused', 'matched', 'cancelled')", name="state_known"),
        CheckConstraint(
            "paused_reason IS NULL OR paused_reason IN ('self', 'expired_twice')", name="paused_reason_known"
        ),
        CheckConstraint("(state = 'paused') = (paused_reason IS NOT NULL)", name="paused_has_reason"),
        CheckConstraint("expiries_in_a_row >= 0", name="expiries_positive"),
        Index(
            "uq_match_requests_one_open_per_format",
            "user_id",
            "format",
            unique=True,
            postgresql_where=text("state IN ('waiting', 'paused')"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    format: Mapped[str] = mapped_column(String(16))
    language_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("languages.id", ondelete="RESTRICT"))
    state: Mapped[str] = mapped_column(String(16), default="waiting")
    paused_reason: Mapped[str | None] = mapped_column(String(16))
    expiries_in_a_row: Mapped[int] = mapped_column(default=0)
    waiting_since: Mapped[datetime] = created_at()
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class Introduction(Base):
    """One offer to two people (a partner) or three to five (a circle, 4.5), with explicit consent from
    each (requirements §3.2). States: offered -> accepted | declined | expired | cancelled. Who said yes
    first is never shown; a decline never says who or why."""

    __tablename__ = "introductions"
    circle_kind: Mapped[str | None] = mapped_column(
        String(16),
        default=lambda ctx: "same_language" if ctx.get_current_parameters()["format"] == "circle" else None,
    )
    second_language_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("languages.id", ondelete="RESTRICT")
    )
    __table_args__ = (
        CheckConstraint(
            "(format='partner' AND "
            "circle_kind IS NULL AND "
            "second_language_id IS NULL) OR "
            "(format='circle' AND "
            "circle_kind IS NOT NULL AND "
            "((circle_kind='same_language' AND "
            "second_language_id IS NULL) OR "
            "(circle_kind='exchange' AND "
            "second_language_id IS NOT NULL AND "
            "second_language_id<>language_id)))",
            name="circle_languages",
        ),
        CheckConstraint("format IN ('partner', 'circle')", name="format_known"),
        CheckConstraint(
            "state IN ('offered', 'accepted', 'declined', 'expired', 'cancelled')", name="state_known"
        ),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        CheckConstraint("(state = 'offered') = (closed_at IS NULL)", name="closed_when_done"),
        Index("ix_introductions_offered_expiry", "expires_at", postgresql_where=text("state = 'offered'")),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    format: Mapped[str] = mapped_column(String(16))
    language_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("languages.id", ondelete="RESTRICT"))
    state: Mapped[str] = mapped_column(String(16), default="offered")
    rules_version: Mapped[str] = mapped_column(String(32))
    # A circle seat (4.5): the invitation to join this open circle room. NULL for a new partner or circle.
    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL", use_alter=True), index=True
    )
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = updated_at()


class IntroductionParticipant(Base):
    """Each person's own answer. `open` (denormalised with `format`) lets the database itself refuse a
    second open introduction for the same person and format, whatever races happen above it."""

    __tablename__ = "introduction_participants"
    __table_args__ = (
        CheckConstraint("response IN ('pending', 'accepted', 'declined')", name="response_known"),
        CheckConstraint("format IN ('partner', 'circle')", name="format_known"),
        CheckConstraint("(response = 'pending') = (responded_at IS NULL)", name="responded_when_answered"),
        Index(
            "uq_introduction_participants_one_open_per_format",
            "user_id",
            "format",
            unique=True,
            postgresql_where=text("open"),
        ),
        Index("ix_introduction_participants_user_id", "user_id"),
        Index(
            "ix_introduction_participants_notice_due",
            "notify_after",
            postgresql_where=text("open AND notified_at IS NULL AND notify_after IS NOT NULL"),
        ),
    )

    introduction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("introductions.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    format: Mapped[str] = mapped_column(String(16))
    open: Mapped[bool] = mapped_column(default=True)
    response: Mapped[str] = mapped_column(String(16), default="pending")
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notify_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # after quiet hours
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # sent once, at most


class PairExclusion(Base):
    """Two people who must not be introduced (again), stored once per pair (low id first). `until` NULL
    means never: after a block or an ended partnership. "Not now" and expiry last 90 days (proposed)."""

    __tablename__ = "pair_exclusions"
    __table_args__ = (
        CheckConstraint("user_low < user_high", name="ordered"),
        CheckConstraint("reason IN ('not_now', 'expired', 'blocked', 'ended')", name="reason_known"),
        CheckConstraint(
            "(reason IN ('blocked', 'ended')) = (until IS NULL)", name="never_for_blocks_and_ends"
        ),
        Index("ix_pair_exclusions_user_high", "user_high"),
    )

    user_low: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    user_high: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    reason: Mapped[str] = mapped_column(String(16))
    until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
