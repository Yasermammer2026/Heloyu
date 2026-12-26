import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import updated_at

STATES = ("draft", "answered", "not_sure")


class ProfileAnswer(Base):
    """One answer to a question about you (ACC-13). Private to its owner: never shown to matches or staff,
    never logged. `revision` rises by one on every write, so two devices can't silently overwrite each
    other. The frequency answer's value lives in `preferences.frequency`; its row holds the state."""

    __tablename__ = "profile_answers"
    __table_args__ = (
        CheckConstraint("question ~ '^[a-z][a-z_]{1,31}$'", name="question_format"),
        CheckConstraint("state IN ('draft', 'answered', 'not_sure')", name="state_known"),
        CheckConstraint("revision >= 1", name="revision_positive"),
        CheckConstraint(
            "state <> 'not_sure' OR (body IS NULL AND cardinality(choices) = 0)", name="not_sure_empty"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    question: Mapped[str] = mapped_column(String(32), primary_key=True)
    state: Mapped[str] = mapped_column(String(16))
    language: Mapped[str | None] = mapped_column(String(16))
    prompt: Mapped[str | None] = mapped_column(String(140))
    starters: Mapped[list[str]] = mapped_column(ARRAY(String(64)), server_default=text("'{}'"), default=list)
    source: Mapped[str | None] = mapped_column(String(12))
    prompt_version: Mapped[int | None] = mapped_column()
    body: Mapped[str | None] = mapped_column(String(300))
    choices: Mapped[list[str]] = mapped_column(ARRAY(String(24)), server_default=text("'{}'"), default=list)
    revision: Mapped[int] = mapped_column(default=1)
    updated_at: Mapped[datetime] = updated_at()


class Prompt(Base):
    __tablename__ = "question_prompts"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    language: Mapped[str] = mapped_column(String(16), primary_key=True)
    wording: Mapped[str] = mapped_column(String(140))
    starters: Mapped[list[str]] = mapped_column(ARRAY(String(64)), server_default=text("'{}'"), default=list)
    source: Mapped[str] = mapped_column(String(12))
    version: Mapped[int] = mapped_column(default=1)
    swaps: Mapped[int] = mapped_column(default=0)
    followup: Mapped[bool] = mapped_column(default=False)
