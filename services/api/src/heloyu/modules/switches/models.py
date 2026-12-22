import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import updated_at

SWITCHES = ("ai_profile", "matching")


class FeatureSwitch(Base):
    """A pause switch staff can flip at run time (audited). No row means "not paused"."""

    __tablename__ = "feature_switches"
    __table_args__ = (CheckConstraint("name IN ('ai_profile', 'matching')", name="name_known"),)

    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    paused: Mapped[bool] = mapped_column(default=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column()  # staff member id; not a foreign key (audit)
    updated_at: Mapped[datetime] = updated_at()
