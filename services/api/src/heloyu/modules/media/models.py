import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, uuid_pk


class MediaObject(Base):
    """A private file someone uploaded (Phase 3: their profile photo). Bytes live in object storage."""

    __tablename__ = "media_objects"
    __table_args__ = (
        CheckConstraint("kind IN ('profile_photo')", name="kind_known"),
        CheckConstraint("size_bytes > 0", name="size_positive"),
        Index(
            "uq_media_objects_one_profile_photo",
            "owner_id",
            unique=True,
            postgresql_where=text("kind = 'profile_photo' AND deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    storage_key: Mapped[str] = mapped_column(String(200), unique=True)
    content_type: Mapped[str] = mapped_column(String(40))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = created_at()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
