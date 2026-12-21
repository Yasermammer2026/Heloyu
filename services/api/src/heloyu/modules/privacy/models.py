"""Data export and account deletion requests (SAF-08, DATA-03)."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, uuid_pk


class ExportStatus(enum.StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    EXPIRED = "expired"


class DeletionStatus(enum.StrEnum):
    SCHEDULED = "scheduled"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


def _values(kind: type[enum.StrEnum]) -> str:
    return ", ".join(f"'{member.value}'" for member in kind)


class DataExport(Base):
    """A copy of someone's data, built in the background and kept privately for a short time."""

    __tablename__ = "data_exports"
    __table_args__ = (
        CheckConstraint(f"status IN ({_values(ExportStatus)})", name="status_known"),
        CheckConstraint(
            "status <> 'ready' OR (storage_key IS NOT NULL AND expires_at IS NOT NULL)", name="ready_complete"
        ),
        Index(
            "uq_data_exports_one_current",
            "user_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'ready')"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default=ExportStatus.PENDING)
    requested_at: Mapped[datetime] = created_at()
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    storage_key: Mapped[str | None] = mapped_column(String(200), unique=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    # One short-lived download link at a time: only its SHA-256 is stored.
    link_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    link_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AccountDeletion(Base):
    """A deletion request: cancellable until `scheduled_for`, then carried out by the retention sweep."""

    __tablename__ = "account_deletions"
    __table_args__ = (
        CheckConstraint(f"status IN ({_values(DeletionStatus)})", name="status_known"),
        CheckConstraint("scheduled_for > requested_at", name="scheduled_after_request"),
        Index(
            "uq_account_deletions_one_scheduled",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'scheduled'"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default=DeletionStatus.SCHEDULED)
    previous_status: Mapped[str] = mapped_column(String(32))
    requested_at: Mapped[datetime] = created_at()
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
