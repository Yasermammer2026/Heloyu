from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class UniversityOut(BaseModel):
    id: str
    name: str
    short_name: str
    city: str | None
    country: str  # the institution's verified country (ISO 3166-1 alpha-2)


class InviteOut(BaseModel):
    """What an invite link says before signing in: only the university, never who made or used it."""

    university: UniversityOut
    valid: bool


class InviteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str = Field(min_length=6, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")


class AttributionOut(BaseModel):
    university: UniversityOut
    attributed_at: datetime


class CampusCodeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)


class CampusCodeOut(BaseModel):
    university: UniversityOut
    expires_in: int  # seconds


class CampusVerifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^\d{6}$")


class MembershipOut(BaseModel):
    university: UniversityOut
    status: Literal["active", "expired"]
    verified_at: datetime
    expires_at: datetime


class CampusOut(BaseModel):
    """The person's Campus state: their membership (if any) and the invite that brought them."""

    membership: MembershipOut | None
    invite: AttributionOut | None
