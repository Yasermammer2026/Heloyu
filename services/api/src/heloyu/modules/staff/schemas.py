import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from heloyu.modules.auth.schemas import Code, Password
from heloyu.modules.staff.models import StaffRole
from heloyu.modules.staff.permissions import Permission


class StaffSignInIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class StaffTokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (the token type name, not a secret)
    expires_in: int


class StaffSignInOut(StaffTokensOut):
    """A first-step (aal1) session: it can only enrol or verify TOTP."""

    mfa: Literal["enrol", "verify"]
    factor_id: str | None


class TotpEnrolmentOut(BaseModel):
    factor_id: str
    secret: str  # shown once, for authenticator apps that can't scan
    uri: str
    qr_code: str  # SVG data URI


class TotpVerifyIn(BaseModel):
    factor_id: str = Field(min_length=1, max_length=64)
    code: str = Code


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=512)


class StaffPasswordForgotIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    language: Literal["en", "ar"] = "en"


class StaffPasswordSetIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    code: str = Code
    password: str = Password


class StaffOut(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str
    role: StaffRole
    active: bool
    created_at: datetime


class StaffMeOut(StaffOut):
    permissions: list[Permission]


class StaffCreateIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    display_name: str = Field(min_length=1, max_length=80)
    role: StaffRole
    language: Literal["en", "ar"] = "en"


class StaffUpdateIn(BaseModel):
    role: StaffRole | None = None
    active: bool | None = None
