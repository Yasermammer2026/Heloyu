"""Staff sign-in with mandatory TOTP, staff management and the separation of staff and product accounts
(ADM-01, SAF-10), against the real test GoTrue, Redis and Mailpit."""

import asyncio
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.core.config import Settings
from heloyu.modules.accounts.models import User
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.staff.models import StaffRole
from tests.support.accounts import PASSWORD, bearer, register_and_verify
from tests.support.mailpit import wait_for_mail
from tests.support.staff import (
    STAFF_PASSWORD,
    first_factor,
    invite,
    set_password,
    staff_email,
    staff_session,
    totp,
    verify,
)

pytestmark = [pytest.mark.integration, pytest.mark.covers("staff", "accounts", "audit")]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --- sign-in ---------------------------------------------------------------------------------------
async def test_a_new_member_sets_a_password_then_must_enrol_and_verify_totp(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    member_id, email, code = await invite(engine, test_settings, StaffRole.MODERATOR)
    # The password code can't be guessed, and the password is the member's own choice.
    wrong = "000000" if code != "000000" else "111111"
    refused = await api.post(
        "/admin/v1/auth/password/set", json={"email": email, "code": wrong, "password": STAFF_PASSWORD}
    )
    assert refused.status_code == 400
    assert refused.json()["error"]["code"] == "invalid_code"
    await set_password(api, email, code)

    pending = await first_factor(api, email)
    assert pending["mfa"] == "enrol"
    assert pending["factor_id"] is None
    # Password alone opens nothing.
    me = await api.get("/admin/v1/me", headers=auth(pending["access_token"]))
    assert me.status_code == 401
    assert me.json()["error"]["code"] == "mfa_required"
    assert (await api.get("/admin/v1/stats", headers=auth(pending["access_token"]))).status_code == 401

    enrolment = (await api.post("/admin/v1/auth/mfa/enrol", headers=auth(pending["access_token"]))).json()
    assert enrolment["secret"]
    assert enrolment["uri"].startswith("otpauth://totp/")
    assert enrolment["qr_code"].startswith("data:image/svg+xml")
    bad = await api.post(
        "/admin/v1/auth/mfa/verify",
        json={
            "factor_id": enrolment["factor_id"],
            "code": "123456" if totp(enrolment["secret"]) != "123456" else "654321",
        },
        headers=auth(pending["access_token"]),
    )
    assert bad.status_code == 400
    used: set[str] = set()
    tokens = await verify(api, pending, enrolment["factor_id"], enrolment["secret"], used)

    me = await api.get("/admin/v1/me", headers=auth(tokens["access_token"]))
    assert me.status_code == 200, me.text
    body = me.json()
    assert body["id"] == member_id
    assert body["role"] == "moderator"
    assert sorted(body["permissions"]) == ["accounts", "overview", "safety"]

    # The next sign-in asks for a code from the authenticator already set up; enrolling again is refused.
    again = await first_factor(api, email)
    assert again["mfa"] == "verify"
    assert again["factor_id"] == enrolment["factor_id"]
    twice = await api.post("/admin/v1/auth/mfa/enrol", headers=auth(again["access_token"]))
    assert twice.status_code == 409
    assert twice.json()["error"]["code"] == "mfa_already_enrolled"
    # A code is accepted once, even inside its time window.
    replay = await api.post(
        "/admin/v1/auth/mfa/verify",
        json={"factor_id": again["factor_id"], "code": next(iter(used))},
        headers=auth(again["access_token"]),
    )
    assert replay.status_code == 400
    await verify(api, again, again["factor_id"], enrolment["secret"], used)

    async with AsyncSession(engine) as db:
        actions = set(
            await db.scalars(select(AuditEvent.action).where(AuditEvent.subject_id == uuid.UUID(member_id)))
        )
    assert {"staff.created", "staff.password_set", "staff.password_accepted", "staff.signed_in"} <= actions


async def test_wrong_passwords_and_unknown_addresses_get_the_same_answer_and_are_limited(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    _, email, code = await invite(engine, test_settings, StaffRole.SUPPORT)
    await set_password(api, email, code)
    unknown = await api.post(
        "/admin/v1/auth/sign-in", json={"email": staff_email("x"), "password": "whatever"}
    )
    wrong = await api.post("/admin/v1/auth/sign-in", json={"email": email, "password": "not the password"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["error"]["code"] == wrong.json()["error"]["code"] == "invalid_credentials"
    for _ in range(4):
        await api.post("/admin/v1/auth/sign-in", json={"email": email, "password": "not the password"})
    limited = await api.post("/admin/v1/auth/sign-in", json={"email": email, "password": STAFF_PASSWORD})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers


async def test_refresh_keeps_aal2_and_sign_out_ends_the_session(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    staff = await staff_session(api, engine, test_settings, StaffRole.OPERATIONS)
    refreshed = await api.post("/admin/v1/auth/refresh", json={"refresh_token": staff.refresh_token})
    assert refreshed.status_code == 200, refreshed.text
    token = refreshed.json()["access_token"]
    assert (await api.get("/admin/v1/me", headers=auth(token))).status_code == 200
    assert (await api.post("/admin/v1/auth/sign-out", headers=auth(token))).status_code == 204
    after = await api.get("/admin/v1/me", headers=auth(token))
    assert after.status_code == 401
    garbage = await api.post("/admin/v1/auth/refresh", json={"refresh_token": "not-a-token"})
    assert garbage.status_code == 401


async def test_forgotten_password_codes_go_only_to_active_staff(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    _, email, code = await invite(engine, test_settings, StaffRole.SUPPORT)
    await set_password(api, email, code)
    stranger = staff_email("nobody")
    for address in (email, stranger):
        accepted = await api.post("/admin/v1/auth/password/forgot", json={"email": address, "language": "ar"})
        assert accepted.status_code == 202
    mails = await wait_for_mail(email)
    assert "هيلويو" in mails[0].subject  # in the language asked for
    new_password = "another long staff password"
    reset = await api.post(
        "/admin/v1/auth/password/set", json={"email": email, "code": mails[0].code, "password": new_password}
    )
    assert reset.status_code == 204
    assert (await first_factor(api, email, new_password))["mfa"] == "enrol"
    unknown = await api.post(
        "/admin/v1/auth/password/set", json={"email": stranger, "code": "123456", "password": new_password}
    )
    assert unknown.status_code == 400


# --- staff and product accounts stay apart -------------------------------------------------------
async def test_staff_accounts_cannot_use_the_app_and_app_accounts_are_not_staff(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    staff = await staff_session(api, engine, test_settings, StaffRole.ADMINISTRATOR)
    async with AsyncSession(engine) as db:
        accounts_before = await db.scalar(select(func.count()).select_from(User))
    product = await api.post("/v1/auth/sign-in", json={"email": staff.email, "password": STAFF_PASSWORD})
    assert product.status_code == 401
    assert product.json()["error"]["code"] == "invalid_credentials"
    assert (await api.get("/v1/me", headers=staff.headers)).status_code == 401
    async with AsyncSession(engine) as db:  # no product account was made for the staff member
        assert await db.scalar(select(func.count()).select_from(User)) == accounts_before

    person = await register_and_verify(api)
    as_staff = await api.get("/admin/v1/me", headers=bearer(person))
    assert as_staff.status_code == 403
    assert as_staff.json()["error"]["code"] == "not_staff"
    refused = await api.post("/admin/v1/auth/sign-in", json={"email": person["email"], "password": PASSWORD})
    assert refused.status_code == 401
    # Their address can't be turned into a staff account either.
    taken = await api.post(
        "/admin/v1/staff",
        json={"email": person["email"], "display_name": "Someone", "role": "support"},
        headers=staff.headers,
    )
    assert taken.status_code == 409
    assert taken.json()["error"]["code"] == "email_in_use"


# --- staff management ------------------------------------------------------------------------------
async def test_administrators_add_change_disable_and_reset_staff(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    admin = await staff_session(api, engine, test_settings, StaffRole.ADMINISTRATOR)
    email = staff_email("new")
    created = await api.post(
        "/admin/v1/staff",
        json={"email": email.upper(), "display_name": " Nadia ", "role": "support"},
        headers=admin.headers,
    )
    assert created.status_code == 201, created.text
    member = created.json()
    assert member["email"] == email
    assert member["display_name"] == "Nadia"
    invitation = (await wait_for_mail(email))[0]
    assert "staff account" in invitation.subject
    duplicate = await api.post(
        "/admin/v1/staff",
        json={"email": email, "display_name": "Nadia", "role": "support"},
        headers=admin.headers,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "staff_exists"
    listed = (await api.get("/admin/v1/staff", headers=admin.headers)).json()
    assert email in [row["email"] for row in listed]

    # The new member signs in; a role change ends their session at once.
    await set_password(api, email, invitation.code)
    pending = await first_factor(api, email)
    enrolment = (await api.post("/admin/v1/auth/mfa/enrol", headers=auth(pending["access_token"]))).json()
    used: set[str] = set()
    tokens = await verify(api, pending, enrolment["factor_id"], enrolment["secret"], used)
    await asyncio.sleep(1.1)  # revocation is by second: tokens issued in an earlier second end
    changed = await api.patch(
        f"/admin/v1/staff/{member['id']}", json={"role": "moderator"}, headers=admin.headers
    )
    assert changed.status_code == 200
    assert changed.json()["role"] == "moderator"
    assert (await api.get("/admin/v1/me", headers=auth(tokens["access_token"]))).status_code == 401

    # A reset authenticator means enrolling again; a disabled member can't sign in at all.
    reset = await api.post(f"/admin/v1/staff/{member['id']}/reset-mfa", headers=admin.headers)
    assert reset.status_code == 204
    assert (await first_factor(api, email))["mfa"] == "enrol"
    disabled = await api.patch(
        f"/admin/v1/staff/{member['id']}", json={"active": False}, headers=admin.headers
    )
    assert disabled.json()["active"] is False
    refused = await api.post("/admin/v1/auth/sign-in", json={"email": email, "password": STAFF_PASSWORD})
    assert refused.status_code == 401
    enabled = await api.patch(f"/admin/v1/staff/{member['id']}", json={"active": True}, headers=admin.headers)
    assert enabled.json()["active"] is True
    assert (await first_factor(api, email))["mfa"] == "enrol"

    # Nobody changes their own account (no lock-outs, no self-promotion).
    for change in ({"role": "support"}, {"active": False}):
        own = await api.patch(f"/admin/v1/staff/{admin.member_id}", json=change, headers=admin.headers)
        assert own.status_code == 409
        assert own.json()["error"]["code"] == "cannot_change_self"
    assert (
        await api.post(f"/admin/v1/staff/{admin.member_id}/reset-mfa", headers=admin.headers)
    ).status_code == 409
    unknown = await api.patch(
        f"/admin/v1/staff/{uuid.uuid4()}", json={"active": False}, headers=admin.headers
    )
    assert unknown.status_code == 404


async def test_only_administrators_manage_staff(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    for role in (StaffRole.SUPPORT, StaffRole.MODERATOR, StaffRole.OPERATIONS):
        staff = await staff_session(api, engine, test_settings, role)
        assert (await api.get("/admin/v1/staff", headers=staff.headers)).status_code == 403
        created = await api.post(
            "/admin/v1/staff",
            json={"email": staff_email("x"), "display_name": "X", "role": "administrator"},
            headers=staff.headers,
        )
        assert created.status_code == 403
        assert created.json()["error"]["code"] == "missing_permission"


async def test_password_codes_are_limited_per_address_without_one_office_sharing_five_attempts(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    """Regression: the per-IP count shared the per-address limit (5 an hour), so staff onboarding behind one
    address (every admin request comes from the admin server) were refused after five set-ups."""
    for _ in range(6):
        _, email, code = await invite(engine, test_settings, StaffRole.SUPPORT)
        await set_password(api, email, code)

    _, email, code = await invite(engine, test_settings, StaffRole.SUPPORT)
    wrong = {"email": email, "code": "000000", "password": STAFF_PASSWORD}
    for _ in range(5):
        assert (await api.post("/admin/v1/auth/password/set", json=wrong)).status_code == 400
    right = {"email": email, "code": code, "password": STAFF_PASSWORD}
    limited = await api.post("/admin/v1/auth/password/set", json=right)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
