import uuid
from datetime import datetime, time

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Time, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, updated_at, uuid_pk
from heloyu.modules.languages.levels import LEVELS
from heloyu.modules.profiles.visibility import SETTABLE as VISIBILITY_FIELDS

MODES = ("text", "voice", "video")
FORMATS = ("partner", "circle")
TIMES = ("mornings", "afternoons", "evenings", "weekends")
COMFORT = ("anyone", "women", "men")
GENDERS = ("woman", "man", "another")
SCOPES = ("campus", "students", "country", "world")
FREQUENCIES = ("weekly", "few_times_a_week", "daily")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _array(values: tuple[str, ...]) -> str:
    return f"ARRAY[{_in(values)}]::varchar[]"


class Profile(Base):
    """What a person tells others about themselves (V3 p. 5). Who sees each field is decided by the
    visibility settings (Phase 3.6); nothing here is public. Gender is optional, Hidden by default,
    and only used for the person's own "Comfortable with" matching preference."""

    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint(f"gender IS NULL OR gender IN ({_in(GENDERS)})", name="gender_known"),
        CheckConstraint("home_country IS NULL OR home_country ~ '^[A-Z]{2}$'", name="home_country_iso"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(String(40))
    home_region: Mapped[str | None] = mapped_column(String(60))  # broad, in their words ("Dublin")
    home_country: Mapped[str | None] = mapped_column(String(2))  # self-declared ISO 3166-1
    days: Mapped[str | None] = mapped_column(String(60))  # "What fills your days?"
    reason: Mapped[str | None] = mapped_column(String(140))  # "Why <language>?"
    three_words: Mapped[str | None] = mapped_column(String(60))
    gender: Mapped[str | None] = mapped_column(String(16))
    # "Your hello" (Phase 4.4): optional, shown only to people they're introduced to or share a room with.
    hello: Mapped[str | None] = mapped_column(String(140))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class UserLanguage(Base):
    """A language someone speaks or is learning (ACC-03). One learning language is active at a time."""

    __tablename__ = "user_languages"
    __table_args__ = (
        UniqueConstraint("user_id", "language_id", "role", name="uq_user_languages_user_language_role"),
        CheckConstraint("role IN ('target', 'spoken')", name="role_known"),
        CheckConstraint(
            f"level IS NULL OR level IN ({_in(LEVELS)})"
            " OR (role = 'spoken' AND level IN ('native', 'not_advanced'))",
            name="level_known",
        ),
        CheckConstraint("role = 'spoken' OR level IS NOT NULL", name="target_has_level"),
        CheckConstraint("role = 'target' OR NOT is_active", name="only_targets_active"),
        Index(
            "uq_user_languages_one_active_target",
            "user_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    language_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("languages.id", ondelete="RESTRICT"))
    role: Mapped[str] = mapped_column(String(8))
    level: Mapped[str | None] = mapped_column(String(16))
    is_active: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = created_at()


class Interest(Base):
    """A topic people love talking about (ACC-05). Configuration: names live in `interest_names`."""

    __tablename__ = "interests"
    __table_args__ = (CheckConstraint("code ~ '^[a-z][a-z_]{1,31}$'", name="code_format"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(String(32), unique=True)
    listed: Mapped[bool] = mapped_column(default=True)
    sort_order: Mapped[int] = mapped_column(default=1000)


class InterestName(Base):
    __tablename__ = "interest_names"
    __table_args__ = (UniqueConstraint("interest_id", "locale", name="uq_interest_names_interest_locale"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    interest_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interests.id", ondelete="CASCADE"))
    locale: Mapped[str] = mapped_column(String(35))
    name: Mapped[str] = mapped_column(String(40))


class UserInterest(Base):
    __tablename__ = "user_interests"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    interest_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interests.id", ondelete="RESTRICT"), primary_key=True
    )


class Preferences(Base):
    """How someone wants to practise (V3 p. 6, ACC-05, ACC-06)."""

    __tablename__ = "preferences"
    exchange_only: Mapped[bool] = mapped_column(server_default="false")
    __table_args__ = (
        CheckConstraint(f"modes <@ {_array(MODES)} AND cardinality(modes) >= 1", name="modes_known"),
        CheckConstraint(f"formats <@ {_array(FORMATS)} AND cardinality(formats) >= 1", name="formats_known"),
        CheckConstraint(f"usually_free <@ {_array(TIMES)}", name="times_known"),
        CheckConstraint(f"comfortable_with IN ({_in(COMFORT)})", name="comfort_known"),
        CheckConstraint(f"scope IN ({_in(SCOPES)})", name="scope_known"),
        CheckConstraint(f"frequency IS NULL OR frequency IN ({_in(FREQUENCIES)})", name="frequency_known"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    modes: Mapped[list[str]] = mapped_column(ARRAY(String(16)))
    formats: Mapped[list[str]] = mapped_column(ARRAY(String(16)))
    usually_free: Mapped[list[str]] = mapped_column(ARRAY(String(16)))
    comfortable_with: Mapped[str] = mapped_column(String(16), default="anyone")
    scope: Mapped[str] = mapped_column(String(16), default="world")
    timezone: Mapped[str] = mapped_column(String(64))  # IANA, from the device; never a location
    frequency: Mapped[str | None] = mapped_column(String(24))  # asked in settings, not in onboarding
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class FieldVisibility(Base):
    """Who sees one profile line (V3 p. 27). A missing row means the line's default tier."""

    __tablename__ = "profile_field_visibility"
    __table_args__ = (
        CheckConstraint(f"field IN ({_in(VISIBILITY_FIELDS)})", name="field_known"),
        CheckConstraint("tier IN ('hidden', 'matches', 'close')", name="tier_known"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    field: Mapped[str] = mapped_column(String(24), primary_key=True)
    tier: Mapped[str] = mapped_column(String(16))
    updated_at: Mapped[datetime] = updated_at()


class UserSettings(Base):
    """App settings (V3 p. 27). Notification choices are stored only: Phase 3 sends no push messages."""

    __tablename__ = "user_settings"
    __table_args__ = (CheckConstraint("quiet_start <> quiet_end", name="quiet_hours_not_empty"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    matching_paused: Mapped[bool] = mapped_column(default=False)  # "Friends stay"
    quiet_hours: Mapped[bool] = mapped_column(default=True)
    quiet_start: Mapped[time] = mapped_column(Time, default=time(22, 0))  # in the person's time zone
    quiet_end: Mapped[time] = mapped_column(Time, default=time(8, 0))
    larger_text: Mapped[bool] = mapped_column(default=False)
    notify_partner_messages: Mapped[bool] = mapped_column(default=True)
    notify_circle_replies: Mapped[bool] = mapped_column(default=True)
    notify_gathering_reminders: Mapped[bool] = mapped_column(default=True)
    notify_reading_nudges: Mapped[bool] = mapped_column(default=False)
    notify_new_introductions: Mapped[bool] = mapped_column(default=True)
    # Show my local time to people I share a room with, when they show theirs too (brief 4.6). Off by
    # default: a time zone narrows down where someone lives.
    share_local_time: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    updated_at: Mapped[datetime] = updated_at()


class ProfilePage(Base):
    """Private draft and an independent publication. Only published is a viewer input."""

    __tablename__ = "profile_pages"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    language: Mapped[str] = mapped_column(String(16), primary_key=True)
    revision: Mapped[int] = mapped_column(default=1)
    model: Mapped[str] = mapped_column(String(64))
    prompt_version: Mapped[int] = mapped_column(default=1)
    inputs: Mapped[dict[str, int]] = mapped_column(JSONB)
    draft: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)
    published: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)
    tiers: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)
    edited: Mapped[list[str]] = mapped_column(JSONB, default=list)
    outdated: Mapped[bool] = mapped_column(default=False)
