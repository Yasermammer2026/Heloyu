import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at

BEHAVIOURS = ("yes", "not_now", "silent")


class TestPerson(Base):
    """A fictional person made by `make test-people` for one real account in a local development app
    (brief 4.8). Their `users` row is fictional: no sign-in, no e-mail, never counted. They may meet only
    `owner_id` (and, in a circle, its other test people), and never in production. Without an owner (the
    account was deleted) they meet nobody."""

    __test__ = False  # not a pytest class
    __tablename__ = "test_people"
    __table_args__ = (CheckConstraint("behaviour IN ('yes', 'not_now', 'silent')", name="behaviour_known"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    behaviour: Mapped[str] = mapped_column(
        String(16)
    )  # yes, not_now (says "Not now"), silent (never answers)
    created_at: Mapped[datetime] = created_at()
