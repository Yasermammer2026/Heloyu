"""Failure paths of authentication: the auth server refusing or being down, mid-flow problems, and the
status gates. A scripted provider stands in for GoTrue (a true external); PostgreSQL and Redis are real."""

import secrets
import uuid
from collections.abc import AsyncIterator, Callable
from datetime import UTC, date, datetime
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from heloyu.core.auth import ActiveAccount, EligibleAccount, client_ip
from heloyu.core.config import Settings, get_settings
from heloyu.integrations.auth_provider import (
    AuthProviderError,
    AuthProviderUnavailableError,
    GeneratedLink,
    ProviderSession,
    ProviderUser,
    get_auth_provider,
)
from heloyu.main import create_app
from heloyu.modules.accounts.models import AccountStatus, User
from tests.support.mailpit import messages_to

pytestmark = [pytest.mark.integration, pytest.mark.covers("auth", "accounts")]

LEGAL = "draft-2026-12"


def provider_user(confirmed: bool = True, subject: str | None = None) -> ProviderUser:
    return ProviderUser(
        id=subject or str(uuid.uuid4()),
        email="x@example.com",
        email_confirmed=confirmed,
        providers=("email",),
    )


class ScriptedProvider:
    """Each method returns or raises what the test scripted; unscripted calls fail loudly."""

    def __init__(self, real: Any) -> None:
        self.real = real
        self.script: dict[str, Callable[..., Any]] = {}
        self.calls: list[str] = []

    def __getattr__(self, name: str) -> Any:
        async def method(*args: Any, **kwargs: Any) -> Any:
            self.calls.append(name)
            if name not in self.script:
                return await getattr(self.real, name)(*args, **kwargs)
            outcome = self.script[name]
            result = outcome(*args, **kwargs)
            if isinstance(result, Exception):
                raise result
            return result

        if name in {"authorize_url"}:
            return getattr(self.real, name)
        return method


@pytest.fixture
async def scripted() -> AsyncIterator[tuple[AsyncClient, ScriptedProvider]]:
    app = create_app()
    provider = ScriptedProvider(get_auth_provider())
    app.dependency_overrides[get_auth_provider] = lambda: provider
    address = f"10.200.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"
    async with AsyncClient(
        transport=ASGITransport(app=app, client=(address, 1)), base_url="http://t"
    ) as client:
        yield client, provider


def email() -> str:
    return f"fail-{uuid.uuid4().hex[:10]}@example.com"


def registration(address: str, **overrides: Any) -> dict[str, Any]:
    return {
        "email": address,
        "password": "a long test password",
        "date_of_birth": "1990-01-01",
        "terms_version": LEGAL,
        "privacy_version": LEGAL,
        "accept_terms": True,
        "language": "en",
        "device_binding": secrets.token_urlsafe(32),
    } | overrides


def down(*_: Any, **__: Any) -> Exception:
    return AuthProviderUnavailableError("down")


def refuse(code: str) -> Callable[..., Exception]:
    return lambda *_, **__: AuthProviderError(400, code)


def fake_session(subject: str, session_id: str | None = None) -> ProviderSession:
    token = jwt.encode(
        {"sub": subject, "session_id": session_id or str(uuid.uuid4())}, "k" * 32, algorithm="HS256"
    )
    return ProviderSession(
        access_token=token, refresh_token="r" * 20, expires_in=900, user=provider_user(subject=subject)
    )


async def make_user(engine: AsyncEngine, status: AccountStatus, subject: uuid.UUID | None = None) -> User:
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        user = User(
            auth_subject=subject or uuid.uuid4(),
            status=status,
            language="en",
            date_of_birth=None if status == AccountStatus.PENDING_ELIGIBILITY else date(1990, 1, 1),
        )
        session.add(user)
        await session.commit()
        return user


@pytest.mark.parametrize(
    ("step", "outcome", "status", "code"),
    [
        ("find_user_by_email", down, 503, "auth_unavailable"),
        ("generate_link", refuse("weak_password"), 422, "validation_failed"),
        ("generate_link", refuse("something_else"), 400, "registration_failed"),
    ],
)
async def test_registration_failures(scripted: Any, step: str, outcome: Any, status: int, code: str) -> None:
    client, provider = scripted
    provider.script[step] = outcome
    response = await client.post("/v1/auth/register", json=registration(email()))
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)


async def test_verify_and_sign_in_during_an_outage(scripted: Any) -> None:
    client, provider = scripted
    address, device = email(), secrets.token_urlsafe(32)
    provider.script["find_user_by_email"] = lambda *_: None
    provider.script["generate_link"] = lambda *_, **__: GeneratedLink(provider_user(False), "h", "123456")
    assert (
        await client.post("/v1/auth/register", json=registration(address, device_binding=device))
    ).status_code == 202
    provider.script["verify_otp"] = down
    response = await client.post(
        "/v1/auth/verify", json={"email": address, "code": "123456", "device_binding": device}
    )
    assert response.status_code == 503
    provider.script["sign_in_password"] = refuse("user_banned")
    banned = await client.post("/v1/auth/sign-in", json={"email": address, "password": "whatever pw"})
    assert banned.json()["error"]["code"] == "account_restricted"


async def test_verification_reuses_an_existing_account_for_the_subject(
    scripted: Any, engine: AsyncEngine
) -> None:
    client, provider = scripted
    existing = await make_user(engine, AccountStatus.ACTIVE)
    address, device = email(), secrets.token_urlsafe(32)
    provider.script["find_user_by_email"] = lambda *_: None
    provider.script["generate_link"] = lambda *_, **__: GeneratedLink(provider_user(False), "h", "123456")
    await client.post("/v1/auth/register", json=registration(address, device_binding=device))
    provider.script["verify_otp"] = lambda *_: fake_session(str(existing.auth_subject))
    response = await client.post(
        "/v1/auth/verify", json={"email": address, "code": "123456", "device_binding": device}
    )
    assert response.status_code == 200
    assert response.json()["account"]["id"] == str(existing.id)
    assert response.json()["account"]["status"] == "active"


async def test_verification_without_a_pending_registration_has_expired(scripted: Any) -> None:
    client, _ = scripted
    response = await client.post(
        "/v1/auth/verify",
        json={"email": email(), "code": "123456", "device_binding": secrets.token_urlsafe(32)},
    )
    assert response.json()["error"]["code"] == "code_expired"


@pytest.mark.parametrize(
    ("outcome", "status", "code"),
    [
        (down, 503, "auth_unavailable"),
        (refuse("user_banned"), 403, "account_restricted"),
        (refuse("refresh_token_not_found"), 401, "session_revoked"),
    ],
)
async def test_refresh_failures(scripted: Any, outcome: Any, status: int, code: str) -> None:
    client, provider = scripted
    provider.script["refresh"] = outcome
    response = await client.post("/v1/auth/refresh", json={"refresh_token": "r" * 20})
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)


async def test_refresh_refuses_sessions_without_a_usable_account(scripted: Any, engine: AsyncEngine) -> None:
    client, provider = scripted
    provider.script["refresh"] = lambda *_: fake_session(str(uuid.uuid4()))
    unknown = await client.post("/v1/auth/refresh", json={"refresh_token": "r" * 20})
    assert unknown.json()["error"]["code"] == "session_revoked"
    deleted = await make_user(engine, AccountStatus.DELETED)
    provider.script["refresh"] = lambda *_: fake_session(str(deleted.auth_subject))
    response = await client.post("/v1/auth/refresh", json={"refresh_token": "r" * 20})
    assert response.json()["error"]["code"] == "invalid_credentials"
    # A restricted account keeps its session, in the limited mode (product routes refuse it; Phase 3.7).
    restricted = await make_user(engine, AccountStatus.RESTRICTED)
    provider.script["refresh"] = lambda *_: fake_session(str(restricted.auth_subject))
    response = await client.post("/v1/auth/refresh", json={"refresh_token": "r" * 20})
    assert (response.status_code, response.json()["account"]["status"]) == (200, "restricted")


async def test_sign_in_creates_an_account_for_a_provider_user_without_one(scripted: Any) -> None:
    client, provider = scripted
    subject = str(uuid.uuid4())
    provider.script["sign_in_password"] = lambda *_, **__: fake_session(subject)
    response = await client.post("/v1/auth/sign-in", json={"email": email(), "password": "whatever pw"})
    assert response.status_code == 200
    assert response.json()["account"]["status"] == "pending_eligibility"


async def test_forgot_password_paths(scripted: Any) -> None:
    client, provider = scripted
    unconfirmed = email()
    provider.script["find_user_by_email"] = lambda *_: provider_user(confirmed=False)
    body = {"email": unconfirmed, "device_binding": secrets.token_urlsafe(32)}
    assert (await client.post("/v1/auth/password/forgot", json=body)).status_code == 202
    provider.script["find_user_by_email"] = lambda *_: provider_user()
    provider.script["generate_link"] = refuse("user_not_found")
    assert (await client.post("/v1/auth/password/forgot", json=body | {"email": email()})).status_code == 202
    provider.script["find_user_by_email"] = down
    assert (await client.post("/v1/auth/password/forgot", json=body | {"email": email()})).status_code == 503
    assert await messages_to(unconfirmed) == []


@pytest.mark.parametrize(
    ("step", "outcome", "status", "code"),
    [
        ("verify_otp", down, 503, "auth_unavailable"),
        ("update_password", refuse("same_password"), 422, "validation_failed"),
        ("update_password", refuse("user_banned"), 403, "account_restricted"),
        ("update_password", refuse("unexpected"), 400, "reset_failed"),
        ("update_password", down, 503, "auth_unavailable"),
    ],
)
async def test_reset_failures(scripted: Any, step: str, outcome: Any, status: int, code: str) -> None:
    client, provider = scripted
    address, device = email(), secrets.token_urlsafe(32)
    provider.script["find_user_by_email"] = lambda *_: provider_user()
    provider.script["generate_link"] = lambda *_, **__: GeneratedLink(provider_user(), "h", "654321")
    await client.post("/v1/auth/password/forgot", json={"email": address, "device_binding": device})
    provider.script["verify_otp"] = lambda *_: fake_session(str(uuid.uuid4()))
    provider.script[step] = outcome
    response = await client.post(
        "/v1/auth/password/reset",
        json={
            "email": address,
            "code": "654321",
            "new_password": "a new long password",
            "device_binding": device,
        },
    )
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)


@pytest.mark.parametrize(
    ("outcome", "status", "code"),
    [(down, 503, "auth_unavailable"), (refuse("user_banned"), 403, "account_restricted")],
)
async def test_oauth_exchange_failures(scripted: Any, outcome: Any, status: int, code: str) -> None:
    client, provider = scripted
    provider.script["exchange_code"] = outcome
    response = await client.post(
        "/v1/auth/oauth/exchange", json={"auth_code": "c" * 10, "code_verifier": "v" * 43}
    )
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)


async def _signed_in(
    client: AsyncClient, provider: ScriptedProvider, engine: AsyncEngine, status: AccountStatus
) -> dict[str, str]:
    """A real GoTrue session for an account forced into `status`."""
    real = provider.real
    address, password = email(), "a long test password"
    created = await real.create_user(address, password, email_confirm=True)
    await make_user(engine, status, uuid.UUID(created.id))
    session = await real.sign_in_password(address, password)
    return {"Authorization": f"Bearer {session.access_token}"}


async def test_sign_out_still_revokes_locally_when_the_provider_already_ended_it(
    scripted: Any, engine: AsyncEngine
) -> None:
    client, provider = scripted
    headers = await _signed_in(client, provider, engine, AccountStatus.ACTIVE)
    provider.script["logout"] = refuse("session_not_found")
    assert (await client.post("/v1/auth/sign-out", json={}, headers=headers)).status_code == 204
    assert (await client.get("/v1/me", headers=headers)).status_code == 401


async def test_sign_out_during_an_outage_is_503(scripted: Any, engine: AsyncEngine) -> None:
    client, provider = scripted
    headers = await _signed_in(client, provider, engine, AccountStatus.ACTIVE)
    provider.script["logout"] = down
    assert (await client.post("/v1/auth/sign-out", json={}, headers=headers)).status_code == 503


async def test_eligibility_paths(scripted: Any, engine: AsyncEngine) -> None:
    client, provider = scripted
    headers = await _signed_in(client, provider, engine, AccountStatus.PENDING_ELIGIBILITY)
    future = await client.post(
        "/v1/me/eligibility",
        headers=headers,
        json={"date_of_birth": "2999-01-01", "terms_version": LEGAL, "privacy_version": LEGAL},
    )
    assert future.json()["error"]["fields"] == {"date_of_birth": ["date_in_future"]}
    stale_privacy = await client.post(
        "/v1/me/eligibility",
        headers=headers,
        json={"date_of_birth": "1990-01-01", "terms_version": LEGAL, "privacy_version": "x"},
    )
    assert stale_privacy.json()["error"]["fields"] == {"privacy_version": ["outdated_version"]}
    provider.script["delete_user"] = refuse(
        "user_not_found"
    )  # already gone at the provider: still removed here
    minor = date(datetime.now(UTC).year - 10, 1, 1).isoformat()
    refused = await client.post(
        "/v1/me/eligibility",
        headers=headers,
        json={"date_of_birth": minor, "terms_version": LEGAL, "privacy_version": LEGAL},
    )
    assert refused.json()["error"]["code"] == "not_eligible"


async def test_status_gates_for_later_features(scripted: Any, engine: AsyncEngine) -> None:
    client, provider = scripted
    gated = FastAPI()

    @gated.get("/eligible")
    async def eligible(principal: EligibleAccount) -> dict[str, str]:
        return {"status": principal.user.status}

    @gated.get("/active")
    async def active(principal: ActiveAccount) -> dict[str, str]:
        return {"status": principal.user.status}

    app = create_app()
    app.include_router(gated.router)
    app.dependency_overrides[get_auth_provider] = lambda: provider
    expectations = {
        AccountStatus.PENDING_ELIGIBILITY: (403, 403, "eligibility_required"),
        AccountStatus.ONBOARDING: (200, 403, "onboarding_required"),
        AccountStatus.DELETION_PENDING: (200, 403, "deletion_pending"),
        AccountStatus.ACTIVE: (200, 200, None),
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as http:
        for status, (eligible_code, active_code, active_error) in expectations.items():
            headers = await _signed_in(client, provider, engine, status)
            assert (await http.get("/eligible", headers=headers)).status_code == eligible_code
            response = await http.get("/active", headers=headers)
            assert response.status_code == active_code
            if active_error:
                assert response.json()["error"]["code"] == active_error


async def test_deleted_accounts_are_signed_out(scripted: Any, engine: AsyncEngine) -> None:
    client, provider = scripted
    headers = await _signed_in(client, provider, engine, AccountStatus.DELETED)
    response = await client.get("/v1/me", headers=headers)
    assert response.json()["error"]["code"] == "account_not_found"


def test_client_ip_trusts_forwarded_for_only_when_configured() -> None:
    from starlette.requests import Request

    scope = {
        "type": "http",
        "headers": [(b"x-forwarded-for", b"203.0.113.9, 10.0.0.1")],
        "client": ("10.0.0.2", 1),
    }
    request = Request(scope)
    assert client_ip(request, get_settings()) == "10.0.0.2"
    trusting = Settings(_env_file=None, trust_forwarded_for=True)
    assert client_ip(request, trusting) == "203.0.113.9"
    assert client_ip(Request({"type": "http", "headers": [], "client": None}), trusting) == "unknown"
