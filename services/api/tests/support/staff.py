"""Staff helpers for integration tests: real staff accounts in the test GoTrue, real TOTP codes (RFC 6238)."""

import base64
import hashlib
import hmac
import re
import struct
import time
import uuid
from dataclasses import dataclass
from typing import Any

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.core.config import Settings
from heloyu.infrastructure.email import OutgoingEmail
from heloyu.integrations.auth_provider.gotrue import GoTrueClient
from heloyu.modules.staff.models import StaffRole
from heloyu.modules.staff.schemas import StaffCreateIn
from heloyu.modules.staff.service import create_staff

STAFF_PASSWORD = "a long staff password 7"
CODE = re.compile(r"\b(\d{6})\b")


def totp(secret: str, at: float | None = None, step: int = 30) -> str:
    key = base64.b32decode(secret.upper() + "=" * (-len(secret) % 8))
    counter = int((time.time() if at is None else at) // step)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{value:06d}"


def staff_email(role: str) -> str:
    return f"staff-{role}-{uuid.uuid4().hex[:10]}@heloyu-staff.example"


@dataclass
class StaffSession:
    member_id: str
    email: str
    role: str
    secret: str
    factor_id: str
    access_token: str
    refresh_token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}


async def invite(
    engine: AsyncEngine, settings: Settings, role: StaffRole, email: str | None = None
) -> tuple[str, str, str]:
    """Creates a staff member as the CLI does; returns (member id, e-mail, the e-mailed password code)."""
    email = email or staff_email(role.value)
    outbox: list[OutgoingEmail] = []
    provider = GoTrueClient(settings)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            member = await create_staff(
                session,
                provider,
                outbox.append,
                StaffCreateIn(email=email, display_name=f"Test {role.value}", role=role),
                actor=None,
            )
    finally:
        await provider.aclose()
    match = CODE.search(outbox[0].text)
    assert match, "no code in the staff invitation"
    return str(member.id), email, match.group(1)


async def set_password(api: AsyncClient, email: str, code: str, password: str = STAFF_PASSWORD) -> None:
    response = await api.post(
        "/admin/v1/auth/password/set", json={"email": email, "code": code, "password": password}
    )
    assert response.status_code == 204, response.text


async def first_factor(api: AsyncClient, email: str, password: str = STAFF_PASSWORD) -> dict[str, Any]:
    response = await api.post("/admin/v1/auth/sign-in", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


async def verify(
    api: AsyncClient, pending: dict[str, Any], factor_id: str, secret: str, used: set[str]
) -> dict[str, Any]:
    """Tries the current, previous and next TOTP steps, skipping used codes (each is accepted once)."""
    headers = {"Authorization": f"Bearer {pending['access_token']}"}
    now = time.time()
    for at in (now, now - 30, now + 30):
        code = totp(secret, at)
        if code in used:
            continue
        response = await api.post(
            "/admin/v1/auth/mfa/verify", json={"factor_id": factor_id, "code": code}, headers=headers
        )
        if response.status_code == 200:
            used.add(code)
            result: dict[str, Any] = response.json()
            return result
    raise AssertionError("no TOTP code was accepted")


async def staff_session(
    api: AsyncClient, engine: AsyncEngine, settings: Settings, role: StaffRole
) -> StaffSession:
    member_id, email, code = await invite(engine, settings, role)
    await set_password(api, email, code)
    pending = await first_factor(api, email)
    assert pending["mfa"] == "enrol"
    enrolled = await api.post(
        "/admin/v1/auth/mfa/enrol", headers={"Authorization": f"Bearer {pending['access_token']}"}
    )
    assert enrolled.status_code == 200, enrolled.text
    enrolment = enrolled.json()
    tokens = await verify(api, pending, enrolment["factor_id"], enrolment["secret"], set())
    return StaffSession(
        member_id=member_id,
        email=email,
        role=role.value,
        secret=enrolment["secret"],
        factor_id=enrolment["factor_id"],
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
    )
