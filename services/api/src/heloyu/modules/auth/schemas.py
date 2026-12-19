from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from heloyu.modules.accounts.schemas import AccountOut, Language

PASSWORD_MIN_LENGTH = 10
Password = Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)
Code = Field(pattern=r"^\d{6}$")
# A random secret the app creates per registration or recovery and keeps on the device. Verification must
# come from the device that asked for it, which defeats pre-registration takeover (ADR 0001).
DeviceBinding = Field(min_length=32, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")


class RegisterIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Password
    date_of_birth: date
    terms_version: str = Field(min_length=1, max_length=32)
    privacy_version: str = Field(min_length=1, max_length=32)
    accept_terms: Literal[True]
    language: Language = "en"
    device_binding: str = DeviceBinding


class AcceptedOut(BaseModel):
    status: Literal["accepted"] = "accepted"


class VerifyIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    code: str = Code
    device_binding: str = DeviceBinding


class SignInIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=8, max_length=512)


class SignOutIn(BaseModel):
    everywhere: bool = False


class ForgotPasswordIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    device_binding: str = DeviceBinding
    language: Language = "en"


class ResetPasswordIn(BaseModel):
    email: EmailStr = Field(max_length=254)
    code: str = Code
    new_password: str = Password
    device_binding: str = DeviceBinding


class OAuthStartOut(BaseModel):
    authorize_url: str


class AuthOptionsOut(BaseModel):
    providers: list[str]
    minimum_age: int
    password_min_length: int


class OAuthExchangeIn(BaseModel):
    auth_code: str = Field(min_length=8, max_length=256)
    code_verifier: str = Field(min_length=43, max_length=128, pattern=r"^[A-Za-z0-9._~-]+$")
    language: Language = "en"


class SessionOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (the token type name, not a secret)
    expires_in: int
    account: AccountOut
