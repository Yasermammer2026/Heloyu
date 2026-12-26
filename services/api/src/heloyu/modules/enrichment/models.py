import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, updated_at


def _tags() -> Mapped[list[str]]:
    return mapped_column(ARRAY(String(32)), server_default=text("'{}'"), default=list)


class ProfileEnrichment(Base):
    """AI suggestions derived from a person's own answers, only with their separate consent (MAT-12/13).

    Private to the owner and used only by matching. `input_hash` names the exact input the suggestions
    came from; a result for any other input is discarded. `removed` holds "category:value" items the
    person removed: they stay removed whatever later runs suggest. Deleted when consent is withdrawn.
    """

    __tablename__ = "profile_enrichments"
    __table_args__ = (
        CheckConstraint("state IN ('pending', 'working', 'ready', 'failed')", name="state_known"),
        CheckConstraint("attempts >= 0", name="attempts_positive"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    state: Mapped[str] = mapped_column(String(16), default="pending")
    input_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    topics: Mapped[list[str]] = _tags()
    communication: Mapped[list[str]] = _tags()
    motivations: Mapped[list[str]] = _tags()
    partner_preferences: Mapped[list[str]] = _tags()
    removed: Mapped[list[str]] = mapped_column(ARRAY(String(64)), server_default=text("'{}'"), default=list)
    vocabulary_version: Mapped[int | None] = mapped_column()
    prompt_version: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(64))
    requested_at: Mapped[datetime] = created_at()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = updated_at()
