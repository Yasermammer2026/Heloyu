import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, updated_at, uuid_pk
from heloyu.modules.languages.levels import LEVEL_SCALES, LEVELS


class MatchingStatus(enum.StrEnum):
    OPEN = "open"  # enough people to match
    WAITLIST = "waitlist"  # selectable; people can join the waiting list
    CLOSED = "closed"  # selectable for a profile, no matching and no waiting list


class WaitlistFormat(enum.StrEnum):
    PARTNER = "partner"
    CIRCLE = "circle"


class Scope(enum.StrEnum):
    CAMPUS = "campus"
    STUDENTS = "students"
    COUNTRY = "country"
    WORLD = "world"


def _values(values: tuple[str, ...] | type[enum.StrEnum]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Language(Base):
    """A language or dialect in the catalogue (LAN-01). Rows are configuration, not a fixed list: any
    number can be added, and dialects point at their language through `parent_id`."""

    __tablename__ = "languages"
    __table_args__ = (
        CheckConstraint("direction IN ('ltr', 'rtl')", name="direction_known"),
        CheckConstraint(f"matching_status IN ({_values(MatchingStatus)})", name="matching_status_known"),
        CheckConstraint(f"level_scale IN ({_values(LEVEL_SCALES)})", name="level_scale_known"),
        CheckConstraint("script ~ '^[A-Z][a-z]{3}$'", name="script_is_iso15924"),
        CheckConstraint("code ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$'", name="code_is_bcp47"),
        CheckConstraint("parent_id IS NULL OR parent_id <> id", name="not_own_parent"),
        Index("uq_languages_code_lower", func.lower(text("code")), unique=True),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(String(35))  # BCP 47, e.g. "ar", "arz", "zh-Hant"
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("languages.id", ondelete="RESTRICT"))
    script: Mapped[str] = mapped_column(String(4))  # ISO 15924
    direction: Mapped[str] = mapped_column(String(3))
    native_name: Mapped[str] = mapped_column(String(100))
    matching_status: Mapped[str] = mapped_column(String(16), default=MatchingStatus.WAITLIST)
    ui_localized: Mapped[bool] = mapped_column(default=False)  # the app's own interface language
    ai_supported: Mapped[bool] = mapped_column(default=False)  # Spark features (none exist yet)
    level_scale: Mapped[str] = mapped_column(String(16), default="cefr")
    listed: Mapped[bool] = mapped_column(default=True)  # hidden from search without deleting history
    sort_order: Mapped[int] = mapped_column(default=1000)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class LanguageName(Base):
    """A name for a language in one locale. Several per locale are allowed (aliases such as "Farsi");
    one per locale is primary and is the one shown."""

    __tablename__ = "language_names"
    __table_args__ = (
        UniqueConstraint("language_id", "locale", "name", name="uq_language_names_language_locale_name"),
        Index(
            "uq_language_names_primary",
            "language_id",
            "locale",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    language_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("languages.id", ondelete="CASCADE"), index=True)
    locale: Mapped[str] = mapped_column(String(35))  # "en", "ar", or the language's own code (native)
    name: Mapped[str] = mapped_column(String(100))
    search_key: Mapped[str] = mapped_column(String(100))
    is_primary: Mapped[bool] = mapped_column(default=False)


class WaitlistEntry(Base):
    """A person waiting for a language to open (LAN-03), with the contact consent that allows telling them."""

    __tablename__ = "language_waitlist"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "language_id", "format", name="uq_language_waitlist_user_language_format"
        ),
        CheckConstraint(f"format IN ({_values(WaitlistFormat)})", name="format_known"),
        CheckConstraint(f"scope IN ({_values(Scope)})", name="scope_known"),
        CheckConstraint(f"level IN ({_values(LEVELS)})", name="level_known"),
        CheckConstraint(
            "offered_language_id IS NULL OR offered_language_id <> language_id", name="pair_differs"
        ),
        Index("ix_language_waitlist_language_format", "language_id", "format"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    language_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("languages.id", ondelete="RESTRICT"))
    offered_language_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("languages.id", ondelete="RESTRICT")
    )
    format: Mapped[str] = mapped_column(String(16))
    level: Mapped[str] = mapped_column(String(16))
    scope: Mapped[str] = mapped_column(String(16))
    consent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("consent_records.id", ondelete="CASCADE"))
    # Told that the language opened (once; 3.8). Entries stay until the person leaves the list.
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
