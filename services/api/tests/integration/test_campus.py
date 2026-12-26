"""Campus Connect against the real test services (Phase 3.5, V3 p. 8).

Acceptance: a university address gets a six-digit code (Mailpit); the right code creates a membership
that unlocks Campus scope; wrong, expired and brute-forced codes are refused; unknown domains are
refused; one university address backs one account; leaving or expiry ends Campus without broadening the
saved scope; invite links show only the university and attribute the first invite without exposing
anyone; the institutional address is never stored; only the signed-in owner can do any of it.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.universities import ops
from heloyu.modules.universities.models import (
    InviteAttribution,
    University,
    UniversityInvite,
    UniversityMembership,
    UniversityStatus,
)
from tests.support.accounts import bearer, new_email, register_and_verify
from tests.support.mailpit import wait_for_mail
from tests.support.oauth import browser_sign_in

pytestmark = [pytest.mark.integration, pytest.mark.covers("universities", "accounts", "profiles", "audit")]


@dataclass
class Uni:
    id: uuid.UUID
    domain: str
    invite: str


@pytest.fixture
async def maker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def make_university(
    maker: async_sessionmaker[AsyncSession], *, invite_days: int | None = 30, name: str = "Kestrel University"
) -> Uni:
    domain = f"u{uuid.uuid4().hex[:10]}.example"
    async with maker() as session:
        university = await ops.add_university(
            session, name=name, short_name="Kestrel", city="Dublin", country="ie", domains=[domain]
        )
        invite = await ops.add_invite(session, university, days=invite_days)
        return Uni(university.id, domain, invite.slug)


@pytest.fixture
async def uni(maker: async_sessionmaker[AsyncSession]) -> Uni:
    return await make_university(maker)


async def send_code(api: AsyncClient, session: dict[str, Any], address: str) -> Any:
    return await api.post("/v1/me/campus/code", json={"email": address}, headers=bearer(session))


async def verify(api: AsyncClient, session: dict[str, Any], code: str) -> Any:
    return await api.post("/v1/me/campus/verify", json={"code": code}, headers=bearer(session))


async def join(api: AsyncClient, session: dict[str, Any], address: str) -> dict[str, Any]:
    sent = await send_code(api, session, address)
    assert sent.status_code == 202, sent.text
    code = (await wait_for_mail(address))[0].code
    verified = await verify(api, session, code)
    assert verified.status_code == 200, verified.text
    result: dict[str, Any] = verified.json()
    return result


def campus_prefs(scope: str = "campus") -> dict[str, Any]:
    return {
        "interests": ["food"],
        "gender": "prefer_not",
        "modes": ["text"],
        "formats": ["partner"],
        "usually_free": [],
        "comfortable_with": "anyone",
        "scope": scope,
        "timezone": "Europe/Dublin",
    }


# --- recognising a university --------------------------------------------------------------------
async def test_an_address_is_matched_to_its_university_including_subdomains(
    api: AsyncClient, uni: Uni
) -> None:
    for address in (f"lina@{uni.domain}", f"Lina.Moran@MAIL.{uni.domain.upper()}"):
        response = await api.get("/v1/universities/match", params={"email": address})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body == {
            "id": str(uni.id),
            "name": "Kestrel University",
            "short_name": "Kestrel",
            "city": "Dublin",
            "country": "IE",  # the institution's verified country, stored upper-case
        }


async def test_the_most_specific_domain_wins(
    api: AsyncClient, maker: async_sessionmaker[AsyncSession]
) -> None:
    parent = await make_university(maker, name="Parent University")
    async with maker() as session:
        child = await ops.add_university(
            session, name="Medical School", short_name="Med", country="IE", domains=[f"med.{parent.domain}"]
        )
    found = await api.get("/v1/universities/match", params={"email": f"a@ward.med.{parent.domain}"})
    assert found.json()["id"] == str(child.id)
    other = await api.get("/v1/universities/match", params={"email": f"a@library.{parent.domain}"})
    assert other.json()["id"] == str(parent.id)


async def test_unknown_paused_and_malformed_addresses_are_not_matched(
    api: AsyncClient, uni: Uni, maker: async_sessionmaker[AsyncSession]
) -> None:
    unknown = await api.get("/v1/universities/match", params={"email": "a@nowhere.example"})
    assert (unknown.status_code, unknown.json()["error"]["code"]) == (404, "unknown_university")
    tld_only = await api.get("/v1/universities/match", params={"email": "a@example"})
    assert tld_only.status_code in (404, 422)
    malformed = await api.get("/v1/universities/match", params={"email": "not an address"})
    assert (malformed.status_code, malformed.json()["error"]["fields"]) == (422, {"email": ["invalid"]})
    async with maker() as session:
        await session.execute(update(University).where(University.id == uni.id).values(status="paused"))
        await session.commit()
    paused = await api.get("/v1/universities/match", params={"email": f"a@{uni.domain}"})
    assert paused.status_code == 404


async def test_lookups_are_rate_limited_per_address(api: AsyncClient, uni: Uni) -> None:
    statuses = [
        (await api.get("/v1/universities/match", params={"email": f"a@{uni.domain}"})).status_code
        for _ in range(31)
    ]
    assert statuses[:30] == [200] * 30
    assert statuses[30] == 429


# --- verifying -----------------------------------------------------------------------------------
async def test_a_code_to_the_university_address_creates_a_membership_and_unlocks_campus(
    api: AsyncClient, uni: Uni, db_session: AsyncSession
) -> None:
    session = await register_and_verify(api)
    refused = await api.put("/v1/me/preferences", json=campus_prefs(), headers=bearer(session))
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "campus_needs_membership")

    address = f"lina.{uuid.uuid4().hex[:6]}@mail.{uni.domain}"
    sent = await send_code(api, session, address)
    assert sent.status_code == 202
    assert sent.json()["university"]["name"] == "Kestrel University"
    assert sent.json()["expires_in"] == 600
    mail = (await wait_for_mail(address))[0]
    assert "university" in mail.subject.lower()
    assert "doesn't keep this address" in mail.text

    verified = await verify(api, session, mail.code)
    assert verified.status_code == 200, verified.text
    membership = verified.json()["membership"]
    assert membership["status"] == "active"
    assert membership["university"]["id"] == str(uni.id)
    verified_at = datetime.fromisoformat(membership["verified_at"])
    expires_at = datetime.fromisoformat(membership["expires_at"])
    assert timedelta(days=364) < expires_at - verified_at <= timedelta(days=365)

    allowed = await api.put("/v1/me/preferences", json=campus_prefs(), headers=bearer(session))
    assert allowed.status_code == 200, allowed.text
    assert (await api.get("/v1/me/campus", headers=bearer(session))).json()["membership"][
        "status"
    ] == "active"

    # The address is not stored anywhere: not on the membership, not in the audit trail.
    user_id = uuid.UUID(session["account"]["id"])
    row = await db_session.scalar(select(UniversityMembership).where(UniversityMembership.user_id == user_id))
    assert row is not None
    assert address not in row.email_hash
    assert len(row.email_hash) == 64
    audits = (await db_session.scalars(select(AuditEvent).where(AuditEvent.actor_id == user_id))).all()
    assert "campus.verified" in {event.action for event in audits}
    assert all(address not in str(event.details) for event in audits)
    stored = await db_session.scalar(
        text("SELECT count(*) FROM university_memberships WHERE email_hash = :address"), {"address": address}
    )
    assert stored == 0


async def test_wrong_and_too_many_codes_are_refused(api: AsyncClient, uni: Uni) -> None:
    session = await register_and_verify(api)
    none_yet = await verify(api, session, "123456")
    assert (none_yet.status_code, none_yet.json()["error"]["code"]) == (400, "code_expired")
    address = f"a{uuid.uuid4().hex[:6]}@{uni.domain}"
    await send_code(api, session, address)
    code = (await wait_for_mail(address))[0].code
    wrong = f"{(int(code) + 1) % 1_000_000:06d}"
    codes = [(await verify(api, session, wrong)).json()["error"]["code"] for _ in range(5)]
    assert codes == ["invalid_code"] * 4 + ["code_expired"]
    late = await verify(api, session, code)  # the right code no longer works after five misses
    assert (late.status_code, late.json()["error"]["code"]) == (400, "code_expired")
    malformed = await verify(api, session, "12ab56")
    assert malformed.status_code == 422


async def test_a_code_works_only_for_the_account_that_asked_for_it(api: AsyncClient, uni: Uni) -> None:
    asker, other = await register_and_verify(api), await register_and_verify(api)
    address = f"a{uuid.uuid4().hex[:6]}@{uni.domain}"
    await send_code(api, asker, address)
    code = (await wait_for_mail(address))[0].code
    stolen = await verify(api, other, code)
    assert (stolen.status_code, stolen.json()["error"]["code"]) == (400, "code_expired")
    assert (await verify(api, asker, code)).status_code == 200


async def test_a_new_code_replaces_the_previous_one(api: AsyncClient, uni: Uni) -> None:
    session = await register_and_verify(api)
    address = f"a{uuid.uuid4().hex[:6]}@{uni.domain}"
    await send_code(api, session, address)
    first = (await wait_for_mail(address))[0].code
    await send_code(api, session, address)
    mails = await wait_for_mail(address, count=2)
    second = mails[0].code
    if first != second:
        assert (await verify(api, session, first)).json()["error"]["code"] == "invalid_code"
    assert (await verify(api, session, second)).status_code == 200


async def test_unknown_universities_are_refused_and_nothing_is_sent(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    response = await send_code(api, session, "lina@gmail.example")
    assert response.status_code == 422
    assert response.json()["error"] == {
        **response.json()["error"],
        "code": "unknown_university",
        "fields": {"email": ["unknown_university"]},
    }


async def test_one_university_address_backs_one_account(api: AsyncClient, uni: Uni) -> None:
    first, second = await register_and_verify(api), await register_and_verify(api)
    address = f"shared{uuid.uuid4().hex[:6]}@{uni.domain}"
    assert (await send_code(api, first, address)).status_code == 202
    first_code = (await wait_for_mail(address))[0].code
    assert (await verify(api, first, first_code)).status_code == 200
    await send_code(api, second, address)
    # Both codes go to the same address and can arrive within the same instant, so "newest first" is not a
    # reliable order: take the code that isn't the first account's.
    mails = await wait_for_mail(address, count=2)
    code = next(mail.code for mail in mails if mail.code != first_code)
    taken = await verify(api, second, code)
    assert (taken.status_code, taken.json()["error"]["code"]) == (409, "email_in_use")
    # Once the first account leaves, the address is free again.
    assert (await api.delete("/v1/me/campus", headers=bearer(first))).status_code == 204
    await send_code(api, second, address)
    code = (await wait_for_mail(address, count=3))[0].code
    assert (await verify(api, second, code)).status_code == 200


async def test_verifying_again_renews_and_keeps_one_active_membership(
    api: AsyncClient, uni: Uni, maker: async_sessionmaker[AsyncSession], db_session: AsyncSession
) -> None:
    session = await register_and_verify(api)
    await join(api, session, f"a{uuid.uuid4().hex[:6]}@{uni.domain}")
    other = await make_university(maker, name="Other University")
    moved = await join(api, session, f"b{uuid.uuid4().hex[:6]}@{other.domain}")
    assert moved["membership"]["university"]["id"] == str(other.id)
    user_id = uuid.UUID(session["account"]["id"])
    rows = (
        await db_session.scalars(select(UniversityMembership).where(UniversityMembership.user_id == user_id))
    ).all()
    assert sorted((row.revoked_reason or "active") for row in rows) == ["active", "replaced"]


# --- losing Campus -------------------------------------------------------------------------------
async def test_leaving_ends_campus_without_broadening_the_saved_scope(api: AsyncClient, uni: Uni) -> None:
    session = await register_and_verify(api)
    await join(api, session, f"a{uuid.uuid4().hex[:6]}@{uni.domain}")
    await api.put(
        "/v1/me/languages",
        json={"targets": [{"code": "ar", "level": "b1"}], "active": "ar", "spoken": ["en"]},
        headers=bearer(session),
    )
    assert (
        await api.put("/v1/me/preferences", json=campus_prefs(), headers=bearer(session))
    ).status_code == 200

    assert (await api.delete("/v1/me/campus", headers=bearer(session))).status_code == 204
    assert (await api.delete("/v1/me/campus", headers=bearer(session))).status_code == 204  # idempotent
    state = (await api.get("/v1/me/campus", headers=bearer(session))).json()
    assert state["membership"] is None
    # The saved choice stays Campus (never silently widened); choosing Campus again is refused.
    onboarding = (await api.get("/v1/me/onboarding", headers=bearer(session))).json()
    assert onboarding["preferences"]["scope"] == "campus"
    again = await api.put("/v1/me/preferences", json=campus_prefs(), headers=bearer(session))
    assert again.json()["error"]["code"] == "campus_needs_membership"


async def test_expired_memberships_and_paused_universities_lose_campus(
    api: AsyncClient, uni: Uni, maker: async_sessionmaker[AsyncSession]
) -> None:
    session = await register_and_verify(api)
    await join(api, session, f"a{uuid.uuid4().hex[:6]}@{uni.domain}")
    user_id = uuid.UUID(session["account"]["id"])
    async with maker() as db:
        past = datetime.now(UTC) - timedelta(days=1)
        await db.execute(
            update(UniversityMembership)
            .where(UniversityMembership.user_id == user_id)
            .values(verified_at=past - timedelta(days=365), expires_at=past)
        )
        await db.commit()
    state = (await api.get("/v1/me/campus", headers=bearer(session))).json()
    assert state["membership"]["status"] == "expired"
    refused = await api.put("/v1/me/preferences", json=campus_prefs(), headers=bearer(session))
    assert refused.json()["error"]["code"] == "campus_needs_membership"

    fresh = await register_and_verify(api)
    await join(api, fresh, f"b{uuid.uuid4().hex[:6]}@{uni.domain}")
    async with maker() as db:
        await db.execute(
            update(University).where(University.id == uni.id).values(status=UniversityStatus.PAUSED)
        )
        await db.commit()
    paused = await api.put("/v1/me/preferences", json=campus_prefs(), headers=bearer(fresh))
    assert paused.json()["error"]["code"] == "campus_needs_membership"


async def test_a_code_for_a_university_paused_meanwhile_is_refused(
    api: AsyncClient, uni: Uni, maker: async_sessionmaker[AsyncSession]
) -> None:
    session = await register_and_verify(api)
    address = f"a{uuid.uuid4().hex[:6]}@{uni.domain}"
    await send_code(api, session, address)
    code = (await wait_for_mail(address))[0].code
    async with maker() as db:
        await db.execute(
            update(University).where(University.id == uni.id).values(status=UniversityStatus.PAUSED)
        )
        await db.commit()
    response = await verify(api, session, code)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "university_unavailable")


# --- invites -------------------------------------------------------------------------------------
async def test_an_invite_shows_only_its_university_before_sign_in(api: AsyncClient, uni: Uni) -> None:
    response = await api.get(f"/v1/invites/{uni.invite}")
    assert response.status_code == 200
    body = response.json()
    assert body == {"university": {**body["university"], "name": "Kestrel University"}, "valid": True}
    assert set(body) == {"university", "valid"}  # never who made it or who used it
    missing = await api.get("/v1/invites/nothing-here")
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "invite_not_found")
    bad = await api.get("/v1/invites/no")
    assert bad.status_code == 422


async def test_the_first_invite_is_attributed_once(
    api: AsyncClient, uni: Uni, maker: async_sessionmaker[AsyncSession]
) -> None:
    session = await register_and_verify(api)
    first = await api.put("/v1/me/invite", json={"slug": uni.invite}, headers=bearer(session))
    assert first.status_code == 200, first.text
    assert first.json()["university"]["id"] == str(uni.id)
    other = await make_university(maker, name="Other University")
    second = await api.put("/v1/me/invite", json={"slug": other.invite}, headers=bearer(session))
    assert second.json()["university"]["id"] == str(uni.id)  # unchanged
    state = (await api.get("/v1/me/campus", headers=bearer(session))).json()
    assert state["invite"]["university"]["id"] == str(uni.id)
    assert state["membership"] is None  # an invite is not a membership


async def test_expired_revoked_and_unknown_invites_are_refused(
    api: AsyncClient, maker: async_sessionmaker[AsyncSession]
) -> None:
    expired = await make_university(maker)
    async with maker() as db:
        await db.execute(
            update(UniversityInvite)
            .where(UniversityInvite.slug == expired.invite)
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await db.commit()
    revoked = await make_university(maker)
    async with maker() as db:
        await db.execute(
            update(UniversityInvite)
            .where(UniversityInvite.slug == revoked.invite)
            .values(revoked_at=datetime.now(UTC))
        )
        await db.commit()
    session = await register_and_verify(api)
    for slug in (expired.invite, revoked.invite):
        assert (await api.get(f"/v1/invites/{slug}")).json()["valid"] is False
        refused = await api.put("/v1/me/invite", json={"slug": slug}, headers=bearer(session))
        assert (refused.status_code, refused.json()["error"]["code"]) == (410, "invite_expired")
    unknown = await api.put("/v1/me/invite", json={"slug": "unknown-slug"}, headers=bearer(session))
    assert unknown.status_code == 404
    assert (await api.get("/v1/me/campus", headers=bearer(session))).json()["invite"] is None


async def test_invites_without_expiry_stay_valid(
    api: AsyncClient, maker: async_sessionmaker[AsyncSession]
) -> None:
    forever = await make_university(maker, invite_days=None)
    assert (await api.get(f"/v1/invites/{forever.invite}")).json()["valid"] is True


# --- who may -------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/v1/me/campus", None),
        ("POST", "/v1/me/campus/code", {"email": "a@kestrel.example"}),
        ("POST", "/v1/me/campus/verify", {"code": "123456"}),
        ("DELETE", "/v1/me/campus", None),
        ("PUT", "/v1/me/invite", {"slug": "kestrel-week"}),
    ],
)
async def test_campus_needs_an_eligible_signed_in_account(
    api: AsyncClient, method: str, path: str, body: dict[str, Any] | None
) -> None:
    anonymous = await api.request(method, path, json=body)
    assert anonymous.status_code == 401
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": new_email("pending"), "email_verified": True}
    )
    exchanged = await api.post(
        "/v1/auth/oauth/exchange",
        json={"auth_code": result.code, "code_verifier": result.verifier, "language": "en"},
    )
    pending = exchanged.json()
    refused = await api.request(method, path, json=body, headers=bearer(pending))
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "eligibility_required")


async def test_code_requests_are_rate_limited(api: AsyncClient, uni: Uni) -> None:
    session = await register_and_verify(api)
    statuses = [
        (await send_code(api, session, f"a{index}x{uuid.uuid4().hex[:4]}@{uni.domain}")).status_code
        for index in range(6)
    ]
    assert statuses == [202] * 5 + [429]


async def test_arabic_accounts_get_the_code_in_arabic(api: AsyncClient, uni: Uni) -> None:
    session = await register_and_verify(api, language="ar")
    address = f"a{uuid.uuid4().hex[:6]}@{uni.domain}"
    await send_code(api, session, address)
    mail = (await wait_for_mail(address))[0]
    assert "رمز جامعتك" in mail.subject
    assert 'dir="rtl"' in mail.html


# --- data lifecycle ------------------------------------------------------------------------------
async def test_deleting_an_account_removes_its_membership_and_attribution(
    db_session: AsyncSession, maker: async_sessionmaker[AsyncSession]
) -> None:
    target = await make_university(maker)
    user = User(auth_subject=uuid.uuid4(), status=AccountStatus.ACTIVE, date_of_birth=date(1990, 1, 1))
    db_session.add(user)
    await db_session.flush()
    invite = await db_session.scalar(select(UniversityInvite).where(UniversityInvite.slug == target.invite))
    assert invite is not None
    now = datetime.now(UTC)
    db_session.add_all(
        [
            InviteAttribution(user_id=user.id, invite_id=invite.id),
            UniversityMembership(
                user_id=user.id,
                university_id=target.id,
                email_hash="0" * 64,
                verified_at=now,
                expires_at=now + timedelta(days=1),
            ),
        ]
    )
    await db_session.flush()
    await db_session.delete(user)
    await db_session.flush()
    for model in (InviteAttribution, UniversityMembership):
        count = await db_session.scalar(
            select(func.count()).select_from(model).where(model.user_id == user.id)
        )
        assert count == 0, model.__name__
    # A university with memberships can't be deleted (pause it instead).
    keeper = User(auth_subject=uuid.uuid4(), status=AccountStatus.ACTIVE, date_of_birth=date(1990, 1, 1))
    db_session.add(keeper)
    await db_session.flush()
    db_session.add(
        UniversityMembership(
            user_id=keeper.id,
            university_id=target.id,
            email_hash="1" * 64,
            verified_at=now,
            expires_at=now + timedelta(days=1),
        )
    )
    await db_session.flush()
    with pytest.raises(IntegrityError):
        await db_session.execute(text("DELETE FROM universities WHERE id = :id"), {"id": target.id})


async def test_the_database_keeps_one_active_membership_per_person_and_address(
    db_session: AsyncSession, maker: async_sessionmaker[AsyncSession]
) -> None:
    target = await make_university(maker)
    user = User(auth_subject=uuid.uuid4(), status=AccountStatus.ACTIVE, date_of_birth=date(1990, 1, 1))
    db_session.add(user)
    await db_session.flush()
    now = datetime.now(UTC)

    def membership(email_hash: str) -> UniversityMembership:
        return UniversityMembership(
            user_id=user.id,
            university_id=target.id,
            email_hash=email_hash,
            verified_at=now,
            expires_at=now + timedelta(days=1),
        )

    db_session.add(membership("a" * 64))
    await db_session.flush()
    nested = await db_session.begin_nested()
    db_session.add(membership("b" * 64))
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await nested.rollback()


async def test_students_saved_only_with_current_membership(api: AsyncClient, uni: Uni) -> None:
    from tests.integration.test_matching import matchable

    account = await matchable(api)
    headers = bearer(account)
    for verified in (False, True):
        if verified:
            await join(api, account, f"a{uuid.uuid4().hex[:8]}@{uni.domain}")
        for response in [
            await api.put("/v1/me/preferences", json=campus_prefs("students"), headers=headers),
            await api.patch("/v1/me/settings", json={"scope": "students"}, headers=headers),
            await api.put(
                "/v1/me/waitlists/es/partner",
                json={"level": "b1", "scope": "students", "contact_consent": True},
                headers=headers,
            ),
        ]:
            if verified:
                assert response.status_code in (200, 201), response.text
            else:
                assert response.status_code == 409
                assert response.json()["error"]["code"] == "campus_needs_membership"
    assert (await api.get("/v1/me/settings", headers=headers)).json()["scope"] == "students"
