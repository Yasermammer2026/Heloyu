"""Authentication against the real test GoTrue, Mailpit, PostgreSQL and Redis (ADR 0001).

Acceptance (Phase 3.2): an adult registers, verifies by e-mailed code, signs in and out; under-18 and missing
consent are refused server-side; responses never reveal whether an e-mail is registered; brute force is
throttled; revoked sessions stop working at once; refresh rotation and reuse detection work; external
sign-in (mock provider) works with PKCE and safe linking; no password is ever stored by Heloyu.
"""

import time
import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.core.config import get_settings
from heloyu.integrations.auth_provider import get_auth_provider
from heloyu.modules.accounts.models import ConsentRecord, User
from heloyu.modules.audit.models import AuditEvent
from tests.support.accounts import (
    LEGAL,
    PASSWORD,
    adult_dob,
    bearer,
    binding,
    new_email,
    register_and_verify,
    registration,
    sign_in,
)
from tests.support.mailpit import CODE, messages_to, wait_for_mail
from tests.support.oauth import browser_sign_in

pytestmark = [pytest.mark.integration, pytest.mark.covers("auth", "accounts", "audit")]


# --- registration ---------------------------------------------------------------------------------
async def test_adult_registers_verifies_and_gets_an_onboarding_session(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    email = new_email("Mixed.Case")
    session = await register_and_verify(api, email)
    assert session["account"]["status"] == "onboarding"
    assert session["account"]["email"] == email.lower()
    assert session["expires_in"] == 900

    me = await api.get("/v1/me", headers=bearer(session))
    assert me.status_code == 200
    assert me.json()["id"] == session["account"]["id"]

    user = await db_session.scalar(select(User).where(User.id == uuid.UUID(session["account"]["id"])))
    assert user is not None
    assert user.date_of_birth is not None
    kinds = set(
        (await db_session.scalars(select(ConsentRecord.kind).where(ConsentRecord.user_id == user.id))).all()
    )
    assert kinds == {"terms", "privacy"}
    actions = set(
        (await db_session.scalars(select(AuditEvent.action).where(AuditEvent.subject_id == user.id))).all()
    )
    assert "account.registered" in actions
    # Heloyu stores no password or password hash anywhere in its own database.
    columns = (
        (
            await db_session.execute(
                text("SELECT column_name FROM information_schema.columns WHERE table_schema='public'")
            )
        )
        .scalars()
        .all()
    )
    # Hashes that are not passwords: legal text digests, pseudonymous IPs, keyed university-address hashes,
    # and the SHA-256 of one-time export download links.
    # input_hash: SHA-256 of the answers sent for optional AI help, so stale results are recognised (4.2).
    allowed = {"content_hash", "ip_hash", "email_hash", "link_hash", "input_hash"}
    assert not [c for c in columns if "password" in c or ("hash" in c and c not in allowed)]


async def test_arabic_registration_sends_arabic_email(api: AsyncClient) -> None:
    email = new_email()
    response = await api.post("/v1/auth/register", json=registration(email, binding(), language="ar"))
    assert response.status_code == 202
    mail = (await wait_for_mail(email))[0]
    assert "هيلويو" in mail.subject
    assert 'dir="rtl"' in mail.html


@pytest.mark.parametrize(
    ("dob", "problem"),
    [
        (lambda: (date.today() - timedelta(days=17 * 365)).isoformat(), "under_minimum_age"),
        (lambda: (date.today() + timedelta(days=2)).isoformat(), "date_in_future"),
        (lambda: "1890-01-01", "date_implausible"),
    ],
)
async def test_ineligible_date_of_birth_is_refused_before_any_account_exists(
    api: AsyncClient, dob: Any, problem: str
) -> None:
    email = new_email()
    response = await api.post("/v1/auth/register", json=registration(email, binding(), date_of_birth=dob()))
    assert response.status_code == 422
    assert response.json()["error"]["fields"] == {"date_of_birth": [problem]}
    assert await get_auth_provider().find_user_by_email(email) is None
    assert await messages_to(email) == []


async def test_seventeen_today_is_refused_but_eighteen_today_is_accepted(api: AsyncClient) -> None:
    today = date.today()
    turning_18_tomorrow = (date(today.year - 18, today.month, today.day) + timedelta(days=1)).isoformat()
    refused = await api.post(
        "/v1/auth/register", json=registration(new_email(), binding(), date_of_birth=turning_18_tomorrow)
    )
    assert refused.status_code == 422
    eighteen_today = (
        today.replace(year=today.year - 18)
        if not (today.month == 2 and today.day == 29)
        else date(today.year - 18, 3, 1)
    )
    accepted = await api.post(
        "/v1/auth/register",
        json=registration(new_email(), binding(), date_of_birth=eighteen_today.isoformat()),
    )
    assert accepted.status_code == 202


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"accept_terms": False}, "accept_terms"),
        ({"password": "short"}, "password"),
        ({"email": "not-an-email"}, "email"),
        ({"device_binding": "short"}, "device_binding"),
        ({"language": "fr"}, "language"),
    ],
)
async def test_invalid_registration_fields_are_named_and_never_echoed(
    api: AsyncClient, override: dict[str, Any], field: str
) -> None:
    response = await api.post("/v1/auth/register", json=registration(new_email(), binding()) | override)
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_failed"
    assert field in body["fields"]
    assert PASSWORD not in response.text


async def test_outdated_legal_version_is_refused(api: AsyncClient) -> None:
    response = await api.post(
        "/v1/auth/register", json=registration(new_email(), binding(), terms_version="old")
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "legal_version_outdated"


async def test_registering_a_confirmed_email_looks_identical_and_warns_the_owner(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    email = session["email"]
    again = await api.post(
        "/v1/auth/register", json=registration(email, binding(), password="attacker password!!")
    )
    fresh = await api.post("/v1/auth/register", json=registration(new_email(), binding()))
    assert again.status_code == fresh.status_code == 202
    assert again.json() == fresh.json()
    # The code and the warning arrive within moments: Mailpit's order between them is not guaranteed.
    mails = await wait_for_mail(email, count=2)
    subjects = sorted(mail.subject for mail in mails)
    assert subjects[0] == "You already have a Heloyu account"
    assert subjects[1].startswith("Your Heloyu code: ")
    warning = next(mail for mail in mails if mail.subject == "You already have a Heloyu account")
    assert CODE.search(warning.text) is None  # the warning never carries a usable code
    # The original password still works; the attempt changed nothing.
    await sign_in(api, email)


async def test_verification_needs_the_registering_device(api: AsyncClient) -> None:
    email = new_email()
    await api.post("/v1/auth/register", json=registration(email, binding()))
    code = (await wait_for_mail(email))[0].code
    response = await api.post(
        "/v1/auth/verify", json={"email": email, "code": code, "device_binding": binding()}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "verification_device_mismatch"


async def test_wrong_codes_are_limited_then_the_code_expires(api: AsyncClient) -> None:
    email, device = new_email(), binding()
    await api.post("/v1/auth/register", json=registration(email, device))
    code = (await wait_for_mail(email))[0].code
    wrong = f"{(int(code) + 1) % 1_000_000:06d}"
    codes = []
    for _ in range(5):
        response = await api.post(
            "/v1/auth/verify", json={"email": email, "code": wrong, "device_binding": device}
        )
        codes.append(response.json()["error"]["code"])
    assert codes == ["invalid_code"] * 4 + ["code_expired"]
    late = await api.post("/v1/auth/verify", json={"email": email, "code": code, "device_binding": device})
    assert late.status_code == 400
    assert late.json()["error"]["code"] == "code_expired"


async def test_a_squatted_unconfirmed_email_is_taken_over_by_the_inbox_owner(api: AsyncClient) -> None:
    email = new_email()
    await api.post("/v1/auth/register", json=registration(email, binding(), password="squatter password 1"))
    owner_device = binding()
    await api.post("/v1/auth/register", json=registration(email, owner_device))
    # Two codes, sent moments apart over SMTP, may arrive in either order: only the owner's latest one
    # verifies, and the squatter's is refused as an invalid code (never accepted for the owner's device).
    outcomes = []
    for mail in await wait_for_mail(email, count=2):
        verified = await api.post(
            "/v1/auth/verify", json={"email": email, "code": mail.code, "device_binding": owner_device}
        )
        outcomes.append(
            verified.status_code if verified.status_code == 200 else verified.json()["error"]["code"]
        )
        if verified.status_code == 200:
            break
    assert outcomes in ([200], ["invalid_code", 200])
    squatter = await api.post("/v1/auth/sign-in", json={"email": email, "password": "squatter password 1"})
    assert squatter.status_code == 401
    await sign_in(api, email)


# --- sign in --------------------------------------------------------------------------------------
async def test_wrong_password_and_unknown_email_get_the_same_answer(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    wrong = await api.post(
        "/v1/auth/sign-in", json={"email": session["email"], "password": "wrong password!!"}
    )
    unknown = await api.post("/v1/auth/sign-in", json={"email": new_email(), "password": "wrong password!!"})
    assert wrong.status_code == unknown.status_code == 401

    def strip(body: dict[str, dict[str, Any]]) -> dict[str, Any]:
        return {k: v for k, v in body["error"].items() if k != "request_id"}

    assert strip(wrong.json()) == strip(unknown.json())


async def test_unverified_account_cannot_sign_in(api: AsyncClient) -> None:
    email = new_email()
    await api.post("/v1/auth/register", json=registration(email, binding()))
    response = await api.post("/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "email_not_verified"


async def test_password_guessing_is_throttled(api: AsyncClient) -> None:
    email = new_email()
    statuses = [
        (
            await api.post("/v1/auth/sign-in", json={"email": email, "password": f"guess number {i}"})
        ).status_code
        for i in range(11)
    ]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429
    blocked = await api.post("/v1/auth/sign-in", json={"email": email, "password": "another guess"})
    assert int(blocked.headers["Retry-After"]) > 0


# --- sessions -------------------------------------------------------------------------------------
# Serial: under parallel load GoTrue sometimes no longer finds a refresh token two rotations old
# ("Refresh Token Not Found"): replaying it is refused but cannot end the family (once in five xdist
# runs, 2026-12-22).
@pytest.mark.serial
async def test_refresh_rotates_and_reuse_ends_the_session_family(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    first = await api.post("/v1/auth/refresh", json={"refresh_token": session["refresh_token"]})
    assert first.status_code == 200
    second = await api.post("/v1/auth/refresh", json={"refresh_token": first.json()["refresh_token"]})
    assert second.status_code == 200
    assert len({session["refresh_token"], first.json()["refresh_token"], second.json()["refresh_token"]}) == 3
    replay = await api.post("/v1/auth/refresh", json={"refresh_token": session["refresh_token"]})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "session_revoked"
    current = await api.post("/v1/auth/refresh", json={"refresh_token": second.json()["refresh_token"]})
    assert current.status_code == 401


async def test_sign_out_revokes_the_access_token_immediately(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    other = await sign_in(api, session["email"])
    out = await api.post("/v1/auth/sign-out", json={}, headers=bearer(session))
    assert out.status_code == 204
    after = await api.get("/v1/me", headers=bearer(session))
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "session_revoked"
    assert (
        await api.post("/v1/auth/refresh", json={"refresh_token": session["refresh_token"]})
    ).status_code == 401
    # Another device stays signed in.
    assert (await api.get("/v1/me", headers=bearer(other))).status_code == 200


async def test_sign_out_everywhere_ends_every_session(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    other = await sign_in(api, session["email"])
    out = await api.post("/v1/auth/sign-out", json={"everywhere": True}, headers=bearer(other))
    assert out.status_code == 204
    assert (await api.get("/v1/me", headers=bearer(session))).status_code == 401
    assert (await api.get("/v1/me", headers=bearer(other))).status_code == 401


@pytest.mark.parametrize("header", [None, "Bearer", "Basic abc", "Bearer not.a.jwt"])
async def test_missing_or_malformed_tokens_are_refused(api: AsyncClient, header: str | None) -> None:
    headers = {"Authorization": header} if header else {}
    response = await api.get("/v1/me", headers=headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_forged_tokens_are_refused(api: AsyncClient) -> None:
    import jwt

    session = await register_and_verify(api)
    claims = jwt.decode(session["access_token"], options={"verify_signature": False})
    key = get_settings().auth_service_key.get_secret_value().encode()
    for forged in (
        jwt.encode(claims, key, algorithm="HS256", headers={"kid": "heloyu-api-service"}),  # alg confusion
        jwt.encode(claims, "x" * 32, algorithm="HS256"),
        session["access_token"][:-4] + ("AAAA" if not session["access_token"].endswith("AAAA") else "BBBB"),
    ):
        response = await api.get("/v1/me", headers={"Authorization": f"Bearer {forged}"})
        assert response.status_code == 401, forged


# --- password recovery ----------------------------------------------------------------------------
async def test_password_reset_with_code_revokes_old_sessions(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    email, device = session["email"], binding()
    assert (
        await api.post("/v1/auth/password/forgot", json={"email": email, "device_binding": device})
    ).status_code == 202
    code = (await wait_for_mail(email, count=2))[0].code
    reset = await api.post(
        "/v1/auth/password/reset",
        json={"email": email, "code": code, "new_password": "a brand new password", "device_binding": device},
    )
    assert reset.status_code == 200, reset.text
    assert (await api.get("/v1/me", headers=bearer(session))).status_code == 401
    fresh = await api.get("/v1/me", headers=bearer(reset.json()))
    assert fresh.status_code == 200, fresh.text
    assert (
        await api.post("/v1/auth/sign-in", json={"email": email, "password": PASSWORD})
    ).status_code == 401
    await sign_in(api, email, "a brand new password")


async def test_forgot_password_for_unknown_email_looks_the_same_and_sends_nothing(api: AsyncClient) -> None:
    email = new_email()
    started = time.monotonic()
    response = await api.post("/v1/auth/password/forgot", json={"email": email, "device_binding": binding()})
    assert response.status_code == 202
    assert response.json() == {"status": "accepted"}
    assert time.monotonic() - started >= 0.6
    assert await messages_to(email) == []


async def test_reset_code_from_another_device_is_refused(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    await api.post("/v1/auth/password/forgot", json={"email": session["email"], "device_binding": binding()})
    code = (await wait_for_mail(session["email"], count=2))[0].code
    response = await api.post(
        "/v1/auth/password/reset",
        json={
            "email": session["email"],
            "code": code,
            "new_password": "a brand new password",
            "device_binding": binding(),
        },
    )
    assert response.status_code == 403


# --- external sign-in (mock provider) -------------------------------------------------------------
async def test_external_sign_in_creates_an_account_that_must_confirm_eligibility(api: AsyncClient) -> None:
    email = new_email("oauth")
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": email, "email_verified": True}
    )
    assert result.code
    exchanged = await api.post(
        "/v1/auth/oauth/exchange",
        json={"auth_code": result.code, "code_verifier": result.verifier, "language": "ar"},
    )
    assert exchanged.status_code == 200, exchanged.text
    session = exchanged.json()
    assert session["account"]["status"] == "pending_eligibility"
    assert session["account"]["language"] == "ar"

    gated = await api.post(
        "/v1/me/eligibility",
        json={"date_of_birth": adult_dob(), "terms_version": "old", "privacy_version": LEGAL},
        headers=bearer(session),
    )
    assert gated.status_code == 409
    confirmed = await api.post(
        "/v1/me/eligibility",
        json={"date_of_birth": adult_dob(), "terms_version": LEGAL, "privacy_version": LEGAL},
        headers=bearer(session),
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "onboarding"
    again = await api.post(
        "/v1/me/eligibility",
        json={"date_of_birth": adult_dob(), "terms_version": LEGAL, "privacy_version": LEGAL},
        headers=bearer(session),
    )
    assert again.status_code == 403


async def test_external_sign_in_under_18_removes_the_account(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    email = new_email("minor")
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": email, "email_verified": True}
    )
    session = (
        await api.post(
            "/v1/auth/oauth/exchange", json={"auth_code": result.code, "code_verifier": result.verifier}
        )
    ).json()
    minor = (date.today() - timedelta(days=16 * 365)).isoformat()
    refused = await api.post(
        "/v1/me/eligibility",
        json={"date_of_birth": minor, "terms_version": LEGAL, "privacy_version": LEGAL},
        headers=bearer(session),
    )
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "not_eligible"
    assert await db_session.scalar(select(User).where(User.id == uuid.UUID(session["account"]["id"]))) is None
    assert await get_auth_provider().find_user_by_email(email) is None
    assert (await api.get("/v1/me", headers=bearer(session))).status_code == 401


async def test_external_sign_in_links_to_an_existing_verified_account(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": session["email"], "email_verified": True}
    )
    exchanged = await api.post(
        "/v1/auth/oauth/exchange", json={"auth_code": result.code, "code_verifier": result.verifier}
    )
    assert exchanged.status_code == 200
    assert exchanged.json()["account"]["id"] == session["account"]["id"]
    assert exchanged.json()["account"]["status"] == "onboarding"


async def test_unverified_provider_email_cannot_take_over_an_account(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": session["email"], "email_verified": False}
    )
    assert result.code is None
    assert result.error == "provider_email_needs_verification"


async def test_code_exchange_needs_the_right_verifier_and_works_once(api: AsyncClient) -> None:
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": new_email(), "email_verified": True}
    )
    wrong = await api.post(
        "/v1/auth/oauth/exchange", json={"auth_code": result.code, "code_verifier": "x" * 43}
    )
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "oauth_failed"
    good = await api.post(
        "/v1/auth/oauth/exchange", json={"auth_code": result.code, "code_verifier": result.verifier}
    )
    assert good.status_code == 200
    replay = await api.post(
        "/v1/auth/oauth/exchange", json={"auth_code": result.code, "code_verifier": result.verifier}
    )
    assert replay.status_code == 400


@pytest.mark.parametrize("provider", ["github", "facebook", "apple"])
async def test_unconfigured_providers_are_unavailable(api: AsyncClient, provider: str) -> None:
    response = await api.get(f"/v1/auth/oauth/{provider}/authorize", params={"code_challenge": "a" * 43})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "provider_unavailable"


async def test_options_list_only_configured_providers(api: AsyncClient) -> None:
    response = await api.get("/v1/auth/options")
    assert response.status_code == 200
    # The test stack enables only the test provider; Apple and Google are not configured here.
    assert response.json() == {"providers": ["keycloak"], "minimum_age": 18, "password_min_length": 10}


# --- restriction and outages ----------------------------------------------------------------------
async def test_restricted_account_loses_access_immediately(api: AsyncClient, engine: AsyncEngine) -> None:
    session = await register_and_verify(api)
    user_id = uuid.UUID(session["account"]["id"])
    async with engine.begin() as connection:  # committed, as a moderator's action would be
        await connection.execute(
            text("UPDATE users SET status = 'restricted' WHERE id = :id"), {"id": user_id}
        )
    product = await api.get("/v1/me/onboarding", headers=bearer(session))  # the very next request
    assert (product.status_code, product.json()["error"]["code"]) == (403, "account_restricted")
    # Signing in still works, into a limited mode: the account itself, its restriction, appeal and support
    # (Phase 3.7, SAF-03); every product route stays refused.
    me = await api.get("/v1/me", headers=bearer(session))
    assert (me.status_code, me.json()["status"]) == (200, "restricted")
    signed_in = await api.post("/v1/auth/sign-in", json={"email": session["email"], "password": PASSWORD})
    assert (signed_in.status_code, signed_in.json()["account"]["status"]) == (200, "restricted")
    again = await api.get(
        "/v1/me/onboarding", headers={"Authorization": f"Bearer {signed_in.json()['access_token']}"}
    )
    assert again.status_code == 403


async def test_auth_provider_outage_is_a_clear_503(api: AsyncClient, free_port: int) -> None:
    from heloyu.integrations.auth_provider import GoTrueClient

    settings = get_settings().model_copy(update={"auth_url": f"http://127.0.0.1:{free_port}"})
    down = GoTrueClient(settings)
    api_app = api._transport.app  # type: ignore[attr-defined]
    api_app.dependency_overrides[get_auth_provider] = lambda: down
    try:
        response = await api.post(
            "/v1/auth/sign-in", json={"email": new_email(), "password": "whatever pass"}
        )
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "auth_unavailable"
    finally:
        await down.aclose()


# --- account and legal ----------------------------------------------------------------------------
async def test_language_preference_is_saved(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    updated = await api.patch("/v1/me", json={"language": "ar"}, headers=bearer(session))
    assert updated.status_code == 200
    assert updated.json()["language"] == "ar"
    assert (await api.patch("/v1/me", json={"language": "de"}, headers=bearer(session))).status_code == 422


@pytest.mark.parametrize(("kind", "locale"), [("terms", "en"), ("privacy", "ar"), ("community_rules", "ar")])
async def test_legal_documents_are_served_as_marked_drafts(api: AsyncClient, kind: str, locale: str) -> None:
    response = await api.get(f"/v1/legal/{kind}", params={"locale": locale})
    assert response.status_code == 200
    document = response.json()
    assert document["is_draft"] is True
    assert document["version"] == LEGAL
    assert ("DRAFT" in document["body"]) if locale == "en" else ("مسودة" in document["body"])


async def test_unknown_legal_kind_is_a_validation_error(api: AsyncClient) -> None:
    assert (await api.get("/v1/legal/cookies")).status_code == 422


async def test_shared_test_device_can_register_a_full_suite_but_email_is_still_limited(
    api: AsyncClient,
) -> None:
    from heloyu.modules.auth.service import REGISTER_EMAIL, REGISTER_IP

    assert get_settings().environment == "test"
    assert REGISTER_IP.limit == 20
    for _ in range(REGISTER_IP.limit + 1):
        response = await api.post("/v1/auth/register", json=registration(new_email(), binding()))
        assert response.status_code == 202
    email = new_email()
    for _ in range(REGISTER_EMAIL.limit):
        response = await api.post("/v1/auth/register", json=registration(email, binding()))
        assert response.status_code == 202
    refused = await api.post("/v1/auth/register", json=registration(email, binding()))
    assert refused.status_code == 429
