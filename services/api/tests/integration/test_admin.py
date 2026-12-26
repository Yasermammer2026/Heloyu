"""Staff operations (ADM-01 to ADM-03): the approved RBAC matrix on every admin route, what staff can
and can't see, moderation decisions through the safety service, support, the catalogue with
waiting-list notices, universities and the audit log. Real test GoTrue, Postgres, Redis and Mailpit."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.core.config import Settings
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.staff.models import StaffRole
from tests.support.accounts import adult_dob, bearer, register_and_verify
from tests.support.mailpit import messages_to, wait_for_mail
from tests.support.onboarding import onboarded
from tests.support.staff import StaffSession, staff_session

pytestmark = [pytest.mark.integration, pytest.mark.covers("admin", "staff", "audit")]

NOBODY = str(uuid.uuid4())
# (method, path, body, permission)
ROUTES: list[tuple[str, str, dict[str, Any] | None, str]] = [
    ("GET", "/admin/v1/stats", None, "overview"),
    ("GET", "/admin/v1/matching", None, "overview"),
    ("PUT", "/admin/v1/switches/ai_profile", {"paused": False}, "switches"),
    ("GET", f"/admin/v1/accounts/lookup?id={NOBODY}", None, "accounts"),
    ("GET", "/admin/v1/cases", None, "safety"),
    ("GET", f"/admin/v1/cases/{NOBODY}", None, "safety"),
    ("POST", f"/admin/v1/cases/{NOBODY}/move", {"to": "in_review"}, "safety"),
    ("POST", f"/admin/v1/accounts/{NOBODY}/restriction", {"reason": "spam"}, "safety"),
    ("POST", f"/admin/v1/restrictions/{NOBODY}/lift", None, "safety"),
    ("GET", "/admin/v1/appeals", None, "safety"),
    ("POST", f"/admin/v1/appeals/{NOBODY}/decision", {"outcome": "upheld"}, "safety"),
    ("GET", "/admin/v1/support", None, "support"),
    ("PATCH", f"/admin/v1/support/{NOBODY}", {"status": "closed"}, "support"),
    ("GET", "/admin/v1/languages", None, "catalogue"),
    ("PATCH", "/admin/v1/languages/zz-none", {"matching_status": "open"}, "catalogue"),
    ("GET", "/admin/v1/universities", None, "catalogue"),
    ("PATCH", f"/admin/v1/universities/{NOBODY}", {"status": "paused"}, "catalogue"),
    ("POST", f"/admin/v1/universities/{NOBODY}/invites", {}, "catalogue"),
    ("POST", f"/admin/v1/invites/{NOBODY}/revoke", None, "catalogue"),
    ("GET", "/admin/v1/audit", None, "audit"),
    ("GET", "/admin/v1/staff", None, "staff"),
]
MATRIX = {
    StaffRole.SUPPORT: {"overview", "accounts", "support"},
    StaffRole.MODERATOR: {"overview", "accounts", "safety"},
    StaffRole.OPERATIONS: {"overview", "catalogue", "switches"},
    StaffRole.ADMINISTRATOR: {
        "overview",
        "accounts",
        "support",
        "safety",
        "catalogue",
        "audit",
        "staff",
        "switches",
    },
}
SENSITIVE_KEYS = {
    "date_of_birth",
    "dob",
    "age",
    "gender",
    "profile",
    "lines",
    "photo",
    "home_region",
    "password",
}


async def call(
    api: AsyncClient, method: str, path: str, body: dict[str, Any] | None, headers: dict[str, str]
) -> Response:
    return await api.request(method, path, json=body, headers=headers)


def keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for item in value.values() for k in keys(item)}
    if isinstance(value, list):
        return {k for item in value for k in keys(item)}
    return set()


# --- who may call what -----------------------------------------------------------------------------
@pytest.mark.parametrize("role", list(StaffRole))
async def test_every_admin_route_follows_the_approved_matrix(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings, role: StaffRole
) -> None:
    staff = await staff_session(api, engine, test_settings, role)
    for method, path, body, permission in ROUTES:
        response = await call(api, method, path, body, staff.headers)
        if permission in MATRIX[role]:
            assert response.status_code != 403, (role, method, path, response.text)
        else:
            assert response.status_code == 403, (role, method, path, response.status_code)
            assert response.json()["error"]["code"] == "missing_permission"


async def test_admin_routes_refuse_anonymous_callers_and_app_accounts(api: AsyncClient) -> None:
    person = await register_and_verify(api)
    for method, path, body, _ in ROUTES:
        assert (await call(api, method, path, body, {})).status_code == 401, path
        refused = await call(api, method, path, body, bearer(person))
        assert refused.status_code == 403, path
        assert refused.json()["error"]["code"] == "not_staff"


# --- accounts ----------------------------------------------------------------------------------------
async def test_account_lookup_is_exact_and_shows_no_personal_profile_data(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    support = await staff_session(api, engine, test_settings, StaffRole.SUPPORT)
    person = await onboarded(api)
    by_email = await api.get(
        "/admin/v1/accounts/lookup", params={"email": person["email"].upper()}, headers=support.headers
    )
    assert by_email.status_code == 200, by_email.text
    found = by_email.json()
    assert found["email"] == person["email"]
    assert found["status"] == "active"
    assert found["restriction"] is None
    assert not keys(found) & SENSITIVE_KEYS
    assert adult_dob() not in by_email.text  # no date of birth anywhere
    by_id = await api.get("/admin/v1/accounts/lookup", params={"id": found["id"]}, headers=support.headers)
    assert by_id.json() == found
    missing = await api.get(
        "/admin/v1/accounts/lookup", params={"email": "nobody-here@example.com"}, headers=support.headers
    )
    assert missing.status_code == 404
    partial = await api.get(
        "/admin/v1/accounts/lookup", params={"email": "example.com"}, headers=support.headers
    )
    assert partial.status_code == 404  # no searching or listing people
    empty = await api.get("/admin/v1/accounts/lookup", headers=support.headers)
    assert empty.status_code == 422


# --- moderation ----------------------------------------------------------------------------------------
async def test_a_report_is_reviewed_the_account_restricted_appealed_and_overturned_by_someone_else(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    first = await staff_session(api, engine, test_settings, StaffRole.MODERATOR)
    second = await staff_session(api, engine, test_settings, StaffRole.MODERATOR)
    reporter = await onboarded(api)
    subject = await onboarded(api)
    subject_id = subject["account"]["id"]
    reported = await api.post(
        "/v1/reports",
        json={"user_id": subject_id, "category": "threats", "details": "said they would find me"},
        headers=bearer(reporter),
    )
    assert reported.status_code == 201

    queue = (await api.get("/admin/v1/cases", headers=first.headers)).json()
    case = next(row for row in queue if row["subject_id"] == subject_id)
    assert case["severity"] == "urgent"
    assert queue[0]["severity"] == "urgent"  # the most severe first
    detail = await api.get(f"/admin/v1/cases/{case['id']}", headers=first.headers)
    assert detail.json()["reports_list"][0]["details"] == "said they would find me"
    assert reporter["account"]["id"] not in detail.text  # who reported is never shown
    assert not keys(detail.json()) & SENSITIVE_KEYS

    reviewing = await api.post(
        f"/admin/v1/cases/{case['id']}/move", json={"to": "in_review"}, headers=first.headers
    )
    assert reviewing.json()["status"] == "in_review"
    wrong = await api.post(f"/admin/v1/cases/{case['id']}/move", json={"to": "open"}, headers=first.headers)
    assert wrong.status_code == 409

    other_case = next(row for row in queue if row["subject_id"] != subject_id) if len(queue) > 1 else None
    if other_case is not None:
        mismatch = await api.post(
            f"/admin/v1/accounts/{subject_id}/restriction",
            json={"reason": "threats", "case_id": other_case["id"]},
            headers=first.headers,
        )
        assert mismatch.status_code == 409
    restricted = await api.post(
        f"/admin/v1/accounts/{subject_id}/restriction",
        json={"reason": "threats", "message": "Threats aren't allowed.", "days": 7, "case_id": case["id"]},
        headers=first.headers,
    )
    assert restricted.status_code == 201, restricted.text
    assert restricted.json()["status"] == "restricted"
    assert (await api.get("/v1/me/profile", headers=bearer(subject))).status_code == 403
    again = await api.post(
        f"/admin/v1/accounts/{subject_id}/restriction", json={"reason": "spam"}, headers=first.headers
    )
    assert again.status_code == 409

    appealed = await api.post("/v1/me/appeal", json={"message": "It was a joke."}, headers=bearer(subject))
    assert appealed.status_code == 201
    waiting = (await api.get("/admin/v1/appeals", headers=first.headers)).json()
    mine = next(row for row in waiting if row["user_id"] == subject_id)
    assert mine["restricted_by_you"] is True
    same = await api.post(
        f"/admin/v1/appeals/{mine['id']}/decision", json={"outcome": "overturned"}, headers=first.headers
    )
    assert same.status_code == 409
    assert same.json()["error"]["code"] == "same_reviewer"
    decided = await api.post(
        f"/admin/v1/appeals/{mine['id']}/decision",
        json={"outcome": "overturned", "note": "Context shows a joke."},
        headers=second.headers,
    )
    assert decided.status_code == 204
    assert (await api.get("/v1/me", headers=bearer(subject))).json()["status"] == "active"
    twice = await api.post(
        f"/admin/v1/appeals/{mine['id']}/decision", json={"outcome": "upheld"}, headers=second.headers
    )
    assert twice.status_code == 409

    async with AsyncSession(engine) as db:
        actions = list(
            await db.scalars(
                select(AuditEvent.action).where(
                    AuditEvent.actor_id.in_([uuid.UUID(first.member_id), uuid.UUID(second.member_id)])
                )
            )
        )
    assert {"safety.case_moved", "safety.restricted", "safety.appeal_decided"} <= set(actions)


async def test_a_moderator_lifts_a_restriction_once(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    moderator = await staff_session(api, engine, test_settings, StaffRole.MODERATOR)
    person = await onboarded(api)
    person_id = person["account"]["id"]
    restricted = (
        await api.post(
            f"/admin/v1/accounts/{person_id}/restriction", json={"reason": "spam"}, headers=moderator.headers
        )
    ).json()
    assert restricted["restriction"]["ends_at"] is None  # until reviewed again
    lifted = await api.post(
        f"/admin/v1/restrictions/{restricted['restriction']['id']}/lift", headers=moderator.headers
    )
    assert lifted.status_code == 200
    assert lifted.json()["status"] == "active"
    assert lifted.json()["restriction"] is None
    again = await api.post(
        f"/admin/v1/restrictions/{restricted['restriction']['id']}/lift", headers=moderator.headers
    )
    assert again.status_code == 409
    unknown = await api.post(
        f"/admin/v1/accounts/{NOBODY}/restriction", json={"reason": "spam"}, headers=moderator.headers
    )
    assert unknown.status_code == 404


# --- support ---------------------------------------------------------------------------------------
async def test_support_staff_see_open_requests_and_update_them(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    support = await staff_session(api, engine, test_settings, StaffRole.SUPPORT)
    person = await onboarded(api)
    asked = await api.post(
        "/v1/support", json={"topic": "privacy", "message": "Where is my data?"}, headers=bearer(person)
    )
    request_id = asked.json()["id"]
    open_rows = (await api.get("/admin/v1/support", headers=support.headers)).json()
    assert any(row["id"] == request_id and row["message"] == "Where is my data?" for row in open_rows)
    answered = await api.patch(
        f"/admin/v1/support/{request_id}", json={"status": "answered"}, headers=support.headers
    )
    assert answered.json()["status"] == "answered"
    still_open = (await api.get("/admin/v1/support", headers=support.headers)).json()
    assert request_id not in [row["id"] for row in still_open]
    done = (await api.get("/admin/v1/support", params={"status": "answered"}, headers=support.headers)).json()
    assert request_id in [row["id"] for row in done]


# --- catalogue -------------------------------------------------------------------------------------
async def test_opening_a_language_tells_its_waiting_list_once_and_only_with_consent(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    operations = await staff_session(api, engine, test_settings, StaffRole.OPERATIONS)
    keeps = await register_and_verify(api)
    withdrew = await register_and_verify(api, language="ar")
    join = {"level": "a2", "scope": "world", "contact_consent": True}
    for person in (keeps, withdrew):
        joined = await api.put("/v1/me/waitlists/nl/partner", json=join, headers=bearer(person))
        assert joined.status_code == 201
    revoked = await api.post("/v1/me/consents/waitlist_contact/revoke", headers=bearer(withdrew))
    assert revoked.status_code == 200
    before = next(
        row
        for row in (await api.get("/admin/v1/languages", headers=operations.headers)).json()
        if row["code"] == "nl"
    )
    assert before["matching_status"] == "waitlist"
    assert before["waiting"] >= 2
    try:
        opened = await api.patch(
            "/admin/v1/languages/nl", json={"matching_status": "open"}, headers=operations.headers
        )
        assert opened.status_code == 200, opened.text
        mails = await wait_for_mail(keeps["email"], count=2)  # the verification code and the notice
        # Both arrive within moments, so Mailpit's order is not guaranteed: check the set, not the order.
        subjects = sorted(mail.subject for mail in mails)
        assert subjects[0] == "Dutch is open on Heloyu"
        assert subjects[1].startswith("Your Heloyu code: ")
        # Withdrawn contact consent: only the verification code, no notice.
        assert len(await messages_to(withdrew["email"])) == 1
        # Closing and opening again doesn't write again.
        await api.patch(
            "/admin/v1/languages/nl", json={"matching_status": "waitlist"}, headers=operations.headers
        )
        await api.patch(
            "/admin/v1/languages/nl", json={"matching_status": "open"}, headers=operations.headers
        )
        assert len(await messages_to(keeps["email"])) == 2
        after = next(
            row
            for row in (await api.get("/admin/v1/languages", headers=operations.headers)).json()
            if row["code"] == "nl"
        )
        assert after["told"] >= 1
    finally:
        await api.patch(
            "/admin/v1/languages/nl", json={"matching_status": "waitlist"}, headers=operations.headers
        )
    unknown = await api.patch(
        "/admin/v1/languages/zz-none", json={"matching_status": "open"}, headers=operations.headers
    )
    assert unknown.status_code == 404


async def test_operations_add_universities_make_and_revoke_invites_and_pause_them(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    operations = await staff_session(api, engine, test_settings, StaffRole.OPERATIONS)
    domain = f"u{uuid.uuid4().hex[:8]}.example"
    created = await api.post(
        "/admin/v1/universities",
        json={
            "name": "Heron University",
            "short_name": "Heron",
            "country": "ie",
            "domains": [f"@{domain.upper()}"],
        },
        headers=operations.headers,
    )
    assert created.status_code == 201, created.text
    university = created.json()
    assert university["domains"] == [domain]
    assert university["country"] == "IE"
    offered = await api.get("/v1/universities/match", params={"email": f"me@{domain}"})
    assert offered.json()["short_name"] == "Heron"
    taken = await api.post(
        "/admin/v1/universities",
        json={"name": "Other", "short_name": "O", "country": "IE", "domains": [domain]},
        headers=operations.headers,
    )
    assert taken.status_code == 409
    bad = await api.post(
        "/admin/v1/universities",
        json={"name": "Other", "short_name": "O", "country": "IE", "domains": ["not a domain"]},
        headers=operations.headers,
    )
    assert bad.status_code == 422
    with_invite = await api.post(
        f"/admin/v1/universities/{university['id']}/invites",
        json={"label": "Freshers", "days": 30},
        headers=operations.headers,
    )
    invite = with_invite.json()["invites"][0]
    assert invite["label"] == "Freshers"
    assert invite["expires_at"] is not None
    revoked = await api.post(f"/admin/v1/invites/{invite['id']}/revoke", headers=operations.headers)
    assert revoked.json()["invites"][0]["revoked_at"] is not None
    paused = await api.patch(
        f"/admin/v1/universities/{university['id']}", json={"status": "paused"}, headers=operations.headers
    )
    assert paused.json()["status"] == "paused"
    before_pause = await api.get("/v1/universities/match", params={"email": f"me@{domain}"})
    assert before_pause.status_code == 404  # paused: no longer offered for Campus Connect


# --- overview and audit ----------------------------------------------------------------------------
async def test_stats_are_aggregates_and_the_audit_log_is_for_administrators(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    admin: StaffSession = await staff_session(api, engine, test_settings, StaffRole.ADMINISTRATOR)
    stats = (await api.get("/admin/v1/stats", headers=admin.headers)).json()
    assert {row["key"] for row in stats["accounts"]} <= {
        "pending_eligibility",
        "onboarding",
        "active",
        "restricted",
        "deletion_pending",
        "deleted",
    }
    assert stats["universities_active"] >= 1  # the seeded test university
    assert not keys(stats) & SENSITIVE_KEYS

    events = (
        await api.get("/admin/v1/audit", params={"action": "staff.", "limit": 5}, headers=admin.headers)
    ).json()
    assert 1 <= len(events) <= 5
    assert all(event["action"].startswith("staff.") for event in events)
    older = (
        await api.get("/admin/v1/audit", params={"before": events[-1]["occurred_at"]}, headers=admin.headers)
    ).json()
    assert all(event["occurred_at"] < events[-1]["occurred_at"] for event in older)
    assert (await api.get("/admin/v1/audit", params={"limit": 500}, headers=admin.headers)).status_code == 422


async def test_page_evidence_only_for_moderation(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    from heloyu.modules.safety.models import Report

    staff = await staff_session(api, engine, test_settings, StaffRole.MODERATOR)
    support = await staff_session(api, engine, test_settings, StaffRole.SUPPORT)
    reporter, subject = await onboarded(api), await onboarded(api)
    sid = uuid.UUID(subject["account"]["id"])
    assert (
        await api.post(
            "/v1/reports", headers=bearer(reporter), json={"user_id": str(sid), "category": "threats"}
        )
    ).status_code == 201
    async with AsyncSession(engine) as db:
        report = await db.scalar(select(Report).where(Report.subject_id == sid))
        assert report
        report.page_snapshot = '{"headline":"evidence-only"}'
        path = f"/admin/v1/cases/{report.case_id}"
        await db.commit()
    assert (await api.get(path, headers=support.headers)).status_code == 403
    assert "evidence-only" not in (await api.get("/admin/v1/cases", headers=staff.headers)).text
    response = await api.get(path, headers=staff.headers)
    assert response.json()["reports_list"][0]["page"] == {"headline": "evidence-only"}

    async with AsyncSession(engine) as db:
        events = list(
            await db.scalars(
                select(AuditEvent).where(
                    AuditEvent.subject_id == uuid.UUID(path.split("/")[-1]),
                    AuditEvent.action == "case.evidence_viewed",
                )
            )
        )
        assert len(events) == 1
        assert events[0].details == {}
