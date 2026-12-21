"""Account helpers for integration tests: real registration through the test GoTrue and Mailpit."""

import secrets
import uuid
from datetime import date
from typing import Any

from httpx import AsyncClient

from tests.support.mailpit import wait_for_mail

PASSWORD = "a long test password 1"
LEGAL = "draft-2026-12"


def new_email(tag: str = "user") -> str:
    return f"{tag}-{uuid.uuid4().hex[:12]}@example.com"


def binding() -> str:
    return secrets.token_urlsafe(32)


def adult_dob(years: int = 30) -> str:
    return date(date.today().year - years, 1, 15).isoformat()


def registration(email: str, device: str, **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "email": email,
        "password": PASSWORD,
        "date_of_birth": adult_dob(),
        "terms_version": LEGAL,
        "privacy_version": LEGAL,
        "accept_terms": True,
        "language": "en",
        "device_binding": device,
    }
    body.update(overrides)
    return body


async def register_and_verify(api: AsyncClient, email: str | None = None, **overrides: Any) -> dict[str, Any]:
    email = email or new_email()
    device = binding()
    response = await api.post("/v1/auth/register", json=registration(email, device, **overrides))
    assert response.status_code == 202, response.text
    code = (await wait_for_mail(email))[0].code
    verified = await api.post(
        "/v1/auth/verify", json={"email": email, "code": code, "device_binding": device}
    )
    assert verified.status_code == 200, verified.text
    session: dict[str, Any] = verified.json()
    session["email"] = email
    return session


def bearer(session: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer {session['access_token']}"}


async def sign_in(api: AsyncClient, email: str, password: str = PASSWORD) -> dict[str, Any]:
    response = await api.post("/v1/auth/sign-in", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result
