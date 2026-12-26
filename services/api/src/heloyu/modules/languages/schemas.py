from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from heloyu.modules.languages.levels import Level

Locale = Literal["en", "ar"]
MatchingStatusOut = Literal["open", "waitlist", "closed"]
Format = Literal["partner", "circle"]
ScopeIn = Literal["campus", "students", "country", "world"]


class LanguageOut(BaseModel):
    code: str
    name: str = Field(description="Primary name in the requested locale (English if it has none).")
    native_name: str
    script: str
    direction: Literal["ltr", "rtl"]
    parent_code: str | None
    matching_status: MatchingStatusOut
    ui_localized: bool
    ai_supported: bool
    level_scale: str


class LanguagePage(BaseModel):
    items: list[LanguageOut]
    next_offset: int | None = Field(description="Pass as `offset` for the next page; null on the last page.")


class LanguageDetail(LanguageOut):
    dialects: list[LanguageOut]


class WaitlistIn(BaseModel):
    level: Level
    scope: ScopeIn = "world"
    offered_language: str | None = Field(
        default=None, max_length=35, description="A language the person can help with in return, if any."
    )
    contact_consent: Literal[True] = Field(
        description="Permission to tell the person when the language opens. Required to join."
    )


class WaitlistOut(BaseModel):
    language: LanguageOut
    offered_language: LanguageOut | None
    format: Format
    level: Level
    scope: ScopeIn
    joined_at: datetime
