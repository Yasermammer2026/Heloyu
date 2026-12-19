import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

Language = Literal["en", "ar"]


class AccountOut(BaseModel):
    id: uuid.UUID
    email: str | None
    status: Literal["pending_eligibility", "onboarding", "active", "restricted", "deletion_pending"]
    language: Language
    created_at: datetime


class AccountUpdate(BaseModel):
    language: Language


class EligibilityIn(BaseModel):
    date_of_birth: date
    terms_version: str = Field(min_length=1, max_length=32)
    privacy_version: str = Field(min_length=1, max_length=32)


class LegalDocumentOut(BaseModel):
    kind: Literal["terms", "privacy", "community_rules"]
    version: str
    locale: Language
    title: str
    body: str
    is_draft: bool
