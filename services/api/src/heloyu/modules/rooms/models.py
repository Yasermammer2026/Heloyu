import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, updated_at, uuid_pk

ROOM_KINDS = ("partner", "circle")


class Room(Base):
    """A persistent private space (CIR-01, CIR-02), created in the same transaction as the final yes.

    A partner room holds two people; a circle room three to five. Only members may read it (404 for
    everyone else). `closed_at` ends it for good: a partnership that ended or a circle that dissolved.
    """

    __tablename__ = "rooms"
    circle_kind: Mapped[str | None] = mapped_column(
        String(16),
        default=lambda ctx: "same_language" if ctx.get_current_parameters()["kind"] == "circle" else None,
    )
    second_language_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("languages.id", ondelete="RESTRICT")
    )
    __table_args__ = (
        CheckConstraint(
            "(kind='partner' AND "
            "circle_kind IS NULL AND "
            "second_language_id IS NULL) OR "
            "(kind='circle' AND "
            "circle_kind IS NOT NULL AND "
            "((circle_kind='same_language' AND "
            "second_language_id IS NULL) OR "
            "(circle_kind='exchange' AND "
            "second_language_id IS NOT NULL AND "
            "second_language_id<>language_id)))",
            name="circle_languages",
        ),
        CheckConstraint("kind IN ('partner', 'circle')", name="kind_known"),
        CheckConstraint("capacity BETWEEN 2 AND 5", name="capacity_range"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(16))
    language_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("languages.id", ondelete="RESTRICT"))
    capacity: Mapped[int] = mapped_column()
    introduction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("introductions.id", ondelete="SET NULL"), unique=True
    )
    created_at: Mapped[datetime] = created_at()
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = updated_at()


class RoomMember(Base):
    """Membership is explicit and never inferred from presence (requirements §3.2). `left_at` ends it."""

    __tablename__ = "room_members"
    __table_args__ = (
        CheckConstraint(
            "left_reason IS NULL OR left_reason IN ('left', 'ended', 'blocked', 'removed', 'deleted')",
            name="left_reason_known",
        ),
        CheckConstraint("kind IN ('partner', 'circle')", name="kind_known"),
        # One place per person and kind (proposed default, DEC-01): one active circle, and one partnership
        # holding the person's partner place. A partnership on a break (CIR-10) holds nobody's place, and
        # one that returned while the person had filled the place with someone new doesn't either; see
        # `introductions/partners.py`, which recomputes the flag on every change.
        Index(
            "uq_room_members_one_active_per_kind",
            "user_id",
            "kind",
            unique=True,
            postgresql_where=text("left_at IS NULL AND holds_place"),
        ),
        Index("ix_room_members_user_id", "user_id"),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # the room's kind, here so the unique index can use it
    joined_at: Mapped[datetime] = created_at()
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    left_reason: Mapped[str | None] = mapped_column(String(16))
    muted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # private to this member
    # The member's own break from this partnership (CIR-10). The partner sees it; only this member ends it.
    on_break_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    holds_place: Mapped[bool] = mapped_column(default=True, server_default=text("true"))


class CloseGrant(Base):
    """The owner lets one person read their Close lines (ACC-10, DEC-02). Explicit, per person, from a
    room they share, and revocable at any time; revoking keeps the row with `revoked_at` for the audit."""

    __tablename__ = "close_grants"
    __table_args__ = (
        CheckConstraint("owner_id <> viewer_id", name="not_self"),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= granted_at", name="revoked_after_granted"),
        Index(
            "uq_close_grants_one_active",
            "owner_id",
            "viewer_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
        Index("ix_close_grants_viewer_id", "viewer_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    viewer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    granted_at: Mapped[datetime] = created_at()
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
