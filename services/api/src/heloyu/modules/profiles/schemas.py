import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from heloyu.modules.languages.levels import Level
from heloyu.modules.languages.schemas import LanguageOut
from heloyu.modules.media.schemas import PhotoOut

Mode = Literal["text", "voice", "video"]
FormatName = Literal["partner", "circle"]
Time = Literal["mornings", "afternoons", "evenings", "weekends"]
Comfort = Literal["anyone", "women", "men"]
Gender = Literal["woman", "man", "another"]
ScopeName = Literal["campus", "country", "world"]
Frequency = Literal["weekly", "few_times_a_week", "daily"]
Step = Literal["languages", "you", "rhythm", "promise"]

# Generous transport caps; the real limits apply after tidying the text (see service.TEXT_LIMITS).
_TEXT = Field(default=None, max_length=400)


class TargetIn(BaseModel):
    code: str = Field(min_length=2, max_length=35)
    level: Level


SpokenLevel = Level | Literal["native", "not_advanced"]


class LanguagesIn(BaseModel):
    spoken_levels: dict[str, SpokenLevel] = Field(default_factory=dict, max_length=10)
    targets: list[TargetIn] = Field(min_length=1, max_length=5)
    active: str = Field(min_length=2, max_length=35, description="Which target is being learned now.")
    spoken: list[str] = Field(min_length=1, max_length=10, description="Languages the person can help with.")


class TargetOut(BaseModel):
    language: LanguageOut
    level: Level
    active: bool


class UserLanguagesOut(BaseModel):
    spoken_levels: dict[str, SpokenLevel]
    targets: list[TargetOut]
    spoken: list[LanguageOut]


class ProfileIn(BaseModel):
    display_name: str = Field(max_length=400)
    home_region: str | None = _TEXT
    days: str | None = _TEXT
    reason: str | None = _TEXT
    three_words: str | None = _TEXT


class ProfileOut(BaseModel):
    display_name: str | None
    home_region: str | None
    home_country: str | None
    days: str | None
    reason: str | None
    three_words: str | None
    gender: Gender | None


class PreferencesIn(BaseModel):
    interests: list[str] = Field(default_factory=list, max_length=12)
    modes: list[Mode] = Field(min_length=1, max_length=3)
    formats: list[FormatName] = Field(min_length=1, max_length=2)
    usually_free: list[Time] = Field(default_factory=list, max_length=4)
    comfortable_with: Comfort = "anyone"
    gender: Gender | None = Field(
        default=None, description="Optional; Hidden by default; only for 'Comfortable with' matching."
    )
    scope: ScopeName = "world"
    home_country: str | None = Field(default=None, min_length=2, max_length=2)
    timezone: str = Field(min_length=1, max_length=64, description="IANA time zone from the device.")
    frequency: Frequency | None = None


class PreferencesOut(BaseModel):
    interests: list[str]
    modes: list[Mode]
    formats: list[FormatName]
    usually_free: list[Time]
    comfortable_with: Comfort
    scope: ScopeName
    timezone: str
    frequency: Frequency | None


class OnboardingOut(BaseModel):
    step: Step = Field(description="The first step still missing; 'promise' when only the last one is left.")
    languages: UserLanguagesOut
    profile: ProfileOut
    preferences: PreferencesOut | None
    spark: bool


class CompleteIn(BaseModel):
    adult_attestation: Literal[True]
    community_rules_version: str = Field(min_length=1, max_length=32)
    spark: bool = Field(default=False, description="Optional AI help in chats. Never a condition of joining.")


class InterestOut(BaseModel):
    code: str
    name: str


class CountryOut(BaseModel):
    code: str
    name: str


VisibilityTier = Literal["hidden", "matches", "close"]
LineField = Literal["home_region", "days", "reason", "age", "three_words", "university"]


class ProfileLineOut(BaseModel):
    field: LineField
    value: str | None
    visibility: VisibilityTier


class MyProfileOut(BaseModel):
    """The owner's own view (V3 p. 27): every line with who sees it."""

    display_name: str | None
    active_language: LanguageOut | None
    photo: PhotoOut | None
    photo_visibility: VisibilityTier = Field(
        description="Who sees the photo; Hidden until the owner chooses."
    )
    lines: list[ProfileLineOut]


class VisibilityIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    visibility: VisibilityTier


class PreviewOut(BaseModel):
    """What a match, or someone close, would see. Phase 3 has no relationships, so this is a preview."""

    viewer: Literal["match", "close"]
    display_name: str | None
    photo_shown: bool = Field(description="Whether this viewer would see the photo.")
    lines: list[ProfileLineOut]


class PersonLineOut(BaseModel):
    field: str
    value: str


class PersonOut(BaseModel):
    approved_page: dict[str, str] = Field(default_factory=dict)
    """Someone you were introduced to or share a room with: only what their visibility choices allow."""

    user_id: uuid.UUID
    display_name: str | None
    hello: str | None
    photo_shown: bool
    lines: list[PersonLineOut]
    test: bool = Field(description='A local test person (development only): the app labels them "Test".')


class QuietHours(BaseModel):
    enabled: bool
    start: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class Notifications(BaseModel):
    partner_messages: bool
    circle_replies: bool
    gathering_reminders: bool
    reading_nudges: bool
    new_introductions: bool


class SettingsOut(BaseModel):
    matching_paused: bool
    spark: bool
    quiet_hours: QuietHours
    larger_text: bool
    share_local_time: bool
    notifications: Notifications
    frequency: Frequency | None
    scope: ScopeName | None
    home_country: str | None


class SettingsIn(BaseModel):
    """Partial update: only the fields sent change."""

    model_config = ConfigDict(extra="forbid")
    matching_paused: bool | None = None
    spark: bool | None = None
    quiet_hours: QuietHours | None = None
    larger_text: bool | None = None
    share_local_time: bool | None = None
    notifications: Notifications | None = None
    frequency: Frequency | None = None
    scope: ScopeName | None = None
    home_country: str | None = Field(default=None, min_length=2, max_length=2)
