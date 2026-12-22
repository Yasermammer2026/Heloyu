"""Revoking every session of an account against real Redis, including an auth server clock running ahead.

Regression (2026-12-22, Phase 4 baseline): under load, a staff token issued a second before a role change
still worked afterwards. Tokens carry the auth server's `iat`; the API compared it with its own clock, so an
auth server clock slightly ahead let a token issued before the revocation look newer than it. Revocation now
covers a small skew margin, and sessions started through the API after a revocation stay valid through the
exemption list."""

import time
import uuid

import pytest
from redis.asyncio import Redis

from heloyu.core.auth import TokenClaims, is_revoked, keep_new_session, revoke_all_sessions
from heloyu.core.config import Settings

pytestmark = [pytest.mark.integration, pytest.mark.covers("auth")]

NOW = 1_800_000_000


def claims(subject: uuid.UUID, session_id: str, issued_at: int) -> TokenClaims:
    return TokenClaims(
        subject=subject,
        session_id=session_id,
        issued_at=issued_at,
        expires_at=issued_at + 900,
        aal="aal1",
        email=None,
    )


@pytest.fixture
def frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "time", lambda: float(NOW))


async def test_a_token_from_an_auth_clock_slightly_ahead_is_still_revoked(
    redis_client: Redis, test_settings: Settings, frozen: None
) -> None:
    subject = uuid.uuid4()
    await revoke_all_sessions(redis_client, subject, test_settings)
    margin = test_settings.auth_revocation_skew_seconds
    assert margin >= 1
    assert await is_revoked(redis_client, claims(subject, "earlier", NOW - 5))
    assert await is_revoked(redis_client, claims(subject, "same-second", NOW))
    assert await is_revoked(redis_client, claims(subject, "auth-clock-ahead", NOW + margin))
    # After the margin, a token is genuinely newer than the revocation.
    assert not await is_revoked(redis_client, claims(subject, "later", NOW + margin + 1))


async def test_a_session_started_through_the_api_after_revocation_stays_valid(
    redis_client: Redis, test_settings: Settings, frozen: None
) -> None:
    subject = uuid.uuid4()
    await revoke_all_sessions(redis_client, subject, test_settings)
    await keep_new_session(redis_client, subject, "new-sign-in")
    assert not await is_revoked(redis_client, claims(subject, "new-sign-in", NOW))
    assert await is_revoked(redis_client, claims(subject, "old-session", NOW))
    # A second revocation ends the kept session too.
    await revoke_all_sessions(redis_client, subject, test_settings)
    assert await is_revoked(redis_client, claims(subject, "new-sign-in", NOW))


async def test_other_accounts_are_untouched(
    redis_client: Redis, test_settings: Settings, frozen: None
) -> None:
    await revoke_all_sessions(redis_client, uuid.uuid4(), test_settings)
    assert not await is_revoked(redis_client, claims(uuid.uuid4(), "someone-else", NOW - 5))
