"""Blocking, reporting, cases, restrictions, appeals and support against the real test services (Phase 3.7).

Acceptance: an active person can block and report someone (Phase 3: development-only fictional people; no
directory exists); a block is two-way and idempotent and can be lifted by the blocker; a report opens or
joins one case per person with the highest severity and never names the reporter; a restricted account
loses every product route at once but can still sign in, read its restriction, appeal once and contact
support; an overturned appeal or an ended restriction restores the previous status; rate limits apply;
only the signed-in person can do any of it.
"""

import uuid
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.core.config import get_settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.safety import policies
from heloyu.modules.safety import service as safety
from heloyu.modules.safety.models import (
    Appeal,
    CaseEvent,
    CaseStatus,
    ModerationCase,
    ReportCategory,
    Restriction,
)
from heloyu.modules.safety.schemas import ReportIn
from tests.support.accounts import PASSWORD, bearer, sign_in
from tests.support.onboarding import onboarded

pytestmark = [pytest.mark.integration, pytest.mark.covers("safety", "accounts", "audit")]


async def fictional(api: AsyncClient, session: dict[str, Any]) -> list[dict[str, str]]:
    response = await api.post("/v1/dev/fictional-people", headers=bearer(session))
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


async def user_of(engine: AsyncEngine, session: dict[str, Any]) -> uuid.UUID:
    return uuid.UUID(session["account"]["id"])


# --- fictional people (development and test only) -------------------------------------------------
async def test_fictional_people_exist_only_outside_production(
    api: AsyncClient, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = await onboarded(api)
    people = await fictional(api, session)
    assert [person["display_name"] for person in people] == ["Maya", "Omar"]
    async with AsyncSession(engine) as db:
        rows = (await db.scalars(select(User).where(User.id.in_([p["user_id"] for p in people])))).all()
    assert all(row.is_fictional and row.status == AccountStatus.ACTIVE for row in rows)

    # Production: the route is not mounted at all...
    from httpx import ASGITransport

    import heloyu.main

    production = get_settings().model_copy(update={"environment": "production"})
    monkeypatch.setattr(heloyu.main, "get_settings", lambda: production)
    app = heloyu.main.create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as prod:
        missing = await prod.post("/v1/dev/fictional-people", headers=bearer(session))
    assert missing.status_code == 404
    # ...and if it ever were, the request itself checks the environment again.
    from heloyu.core.config import get_settings as settings_dependency
    from heloyu.modules.safety.fictional import router as fictional_router

    app.include_router(fictional_router)
    app.dependency_overrides[settings_dependency] = lambda: production
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as prod:
        refused = await prod.post("/v1/dev/fictional-people", headers=bearer(session))
    assert refused.status_code == 404


# --- blocks ---------------------------------------------------------------------------------------
async def test_blocking_is_two_way_idempotent_and_listed(api: AsyncClient, engine: AsyncEngine) -> None:
    session = await onboarded(api)
    me = await user_of(engine, session)
    maya, omar = await fictional(api, session)
    for _ in range(2):  # twice: nothing changes the second time
        response = await api.post("/v1/blocks", json={"user_id": maya["user_id"]}, headers=bearer(session))
        assert response.status_code == 204
    listed = (await api.get("/v1/me/blocks", headers=bearer(session))).json()
    assert [(p["user_id"], p["display_name"]) for p in listed] == [(maya["user_id"], "Maya")]
    async with AsyncSession(engine) as db:
        maya_id = uuid.UUID(maya["user_id"])
        assert await policies.is_blocked(db, me, maya_id)
        assert await policies.is_blocked(db, maya_id, me)  # both ways
        assert not await policies.is_blocked(db, me, uuid.UUID(omar["user_id"]))
        assert await policies.blocked_either_way(db, maya_id) == {me}
        audits = (
            await db.scalars(
                select(AuditEvent).where(AuditEvent.actor_id == me, AuditEvent.action == "safety.blocked")
            )
        ).all()
    assert len(audits) == 1

    assert (await api.delete(f"/v1/blocks/{maya['user_id']}", headers=bearer(session))).status_code == 204
    assert (await api.delete(f"/v1/blocks/{maya['user_id']}", headers=bearer(session))).status_code == 204
    assert (await api.get("/v1/me/blocks", headers=bearer(session))).json() == []


async def test_blocks_refuse_self_unknown_and_bad_input(api: AsyncClient) -> None:
    session = await onboarded(api)
    me = session["account"]["id"]
    myself = await api.post("/v1/blocks", json={"user_id": me}, headers=bearer(session))
    assert (myself.status_code, myself.json()["error"]["fields"]) == (422, {"user_id": ["self"]})
    unknown = await api.post("/v1/blocks", json={"user_id": str(uuid.uuid4())}, headers=bearer(session))
    assert (unknown.status_code, unknown.json()["error"]["code"]) == (404, "not_found")
    assert (await api.post("/v1/blocks", json={"user_id": "x"}, headers=bearer(session))).status_code == 422
    extra = await api.post("/v1/blocks", json={"user_id": me, "note": "x"}, headers=bearer(session))
    assert extra.status_code == 422


# --- reports and cases ----------------------------------------------------------------------------
async def test_reports_share_one_case_take_the_highest_severity_and_hide_the_reporter(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    first, second = await onboarded(api), await onboarded(api)
    maya, _ = await fictional(api, first)
    spam = await api.post(
        "/v1/reports", json={"user_id": maya["user_id"], "category": "spam"}, headers=bearer(first)
    )
    assert spam.status_code == 201, spam.text
    assert spam.json()["status"] == "received"
    threat = await api.post(
        "/v1/reports",
        json={
            "user_id": maya["user_id"],
            "category": "threats",
            "details": "تهديد في الرسائل",
            "also_block": True,
        },
        headers=bearer(second),
    )
    assert threat.status_code == 201
    async with AsyncSession(engine) as db:
        cases = (
            await db.scalars(
                select(ModerationCase).where(ModerationCase.subject_id == uuid.UUID(maya["user_id"]))
            )
        ).all()
        assert len(cases) == 1
        assert (cases[0].status, cases[0].severity) == ("open", "urgent")
        events = (await db.scalars(select(CaseEvent).where(CaseEvent.case_id == cases[0].id))).all()
    notes = " ".join(event.note or "" for event in events)
    for reporter in (first, second):
        assert reporter["account"]["id"] not in notes
    # "Also block" blocked for the second reporter only.
    assert [p["user_id"] for p in (await api.get("/v1/me/blocks", headers=bearer(second))).json()] == [
        maya["user_id"]
    ]
    assert (await api.get("/v1/me/blocks", headers=bearer(first))).json() == []
    mine = (await api.get("/v1/me/reports", headers=bearer(first))).json()
    assert [(r["category"], r["status"]) for r in mine] == [("spam", "received")]


async def test_reports_are_validated_and_rate_limited(api: AsyncClient) -> None:
    session = await onboarded(api)
    maya, _ = await fictional(api, session)
    for body in (
        {"user_id": maya["user_id"], "category": "gossip"},
        {"user_id": maya["user_id"], "category": "spam", "details": "x" * 1001},
        {"user_id": session["account"]["id"], "category": "spam"},
    ):
        assert (await api.post("/v1/reports", json=body, headers=bearer(session))).status_code == 422
    fresh = await onboarded(api)  # invalid attempts above count too: measure the limit on a clean account
    codes = [
        (
            await api.post(
                "/v1/reports", json={"user_id": maya["user_id"], "category": "spam"}, headers=bearer(fresh)
            )
        ).status_code
        for _ in range(safety.REPORTS.limit + 1)
    ]
    assert codes[-1] == 429
    assert set(codes[:-1]) == {201}


async def test_case_moves_follow_the_state_machine(
    api: AsyncClient, db_session: AsyncSession, redis_client: Redis
) -> None:
    session = await onboarded(api)
    maya, _ = await fictional(api, session)
    await api.post(
        "/v1/reports", json={"user_id": maya["user_id"], "category": "hate"}, headers=bearer(session)
    )
    case = await db_session.scalar(
        select(ModerationCase).where(ModerationCase.subject_id == uuid.UUID(maya["user_id"]))
    )
    assert case is not None
    staff = uuid.uuid4()
    with pytest.raises(Exception, match="can't go from open to closed"):
        await safety.move_case(db_session, case, CaseStatus.CLOSED, actor_id=staff)
    for target in (CaseStatus.IN_REVIEW, CaseStatus.ACTIONED, CaseStatus.CLOSED):
        await safety.move_case(db_session, case, target, actor_id=staff, resolution="warned")
    assert case.closed_at is not None
    # A new report opens a new case; the closed one can't be reopened while that one is active.
    await safety.report(
        db_session,
        redis_client,
        await db_session.get(User, uuid.UUID(session["account"]["id"])),  # type: ignore[arg-type]
        ReportIn(user_id=uuid.UUID(maya["user_id"]), category=ReportCategory.SPAM),
    )
    with pytest.raises(Exception, match="already has a case"):
        await safety.move_case(db_session, case, CaseStatus.IN_REVIEW, actor_id=staff)
    # Once the other case is finished, the closed one can be reopened with new information.
    newer = await db_session.scalar(
        select(ModerationCase).where(
            ModerationCase.subject_id == uuid.UUID(maya["user_id"]), ModerationCase.id != case.id
        )
    )
    assert newer is not None
    for target in (CaseStatus.DISMISSED, CaseStatus.CLOSED):
        await safety.move_case(db_session, newer, target, actor_id=staff)
    await safety.move_case(db_session, case, CaseStatus.IN_REVIEW, actor_id=staff)
    assert case.status == CaseStatus.IN_REVIEW
    assert case.closed_at is None
    moves = (await db_session.scalars(select(CaseEvent).where(CaseEvent.case_id == case.id))).all()
    assert [m.to_status for m in moves if m.kind == "status_changed"] == [
        "in_review",
        "actioned",
        "closed",
        "in_review",
    ]


# --- restrictions, appeals ------------------------------------------------------------------------
async def restrict(engine: AsyncEngine, session: dict[str, Any], ends_in: timedelta | None = None) -> None:
    async with AsyncSession(engine, expire_on_commit=False) as db:
        user = await db.get(User, uuid.UUID(session["account"]["id"]))
        assert user is not None
        await safety.restrict(
            db,
            user,
            reason=ReportCategory.HARASSMENT,
            message="Repeated unwanted messages.",
            ends_at=utcnow() + ends_in if ends_in else None,
            staff_id=uuid.uuid4(),
        )
        await db.commit()


async def test_a_restricted_person_keeps_only_their_restriction_appeal_and_support(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await onboarded(api)
    await restrict(engine, session)
    for method, path in (("get", "/v1/me/profile"), ("get", "/v1/me/settings"), ("get", "/v1/me/blocks")):
        response = await api.request(method, path, headers=bearer(session))
        assert (response.status_code, response.json()["error"]["code"]) == (403, "account_restricted")
    me = await api.get("/v1/me", headers=bearer(session))
    assert (me.status_code, me.json()["status"]) == (200, "restricted")
    again = await sign_in(api, session["email"], PASSWORD)  # signing in works, into the limited mode
    restriction = (await api.get("/v1/me/restriction", headers=bearer(again))).json()["restriction"]
    assert (restriction["reason"], restriction["message"], restriction["appeal"]) == (
        "harassment",
        "Repeated unwanted messages.",
        None,
    )
    appealed = await api.post(
        "/v1/me/appeal", json={"message": "It was a misunderstanding."}, headers=bearer(again)
    )
    assert appealed.status_code == 201
    assert appealed.json()["restriction"]["appeal"]["status"] == "submitted"
    twice = await api.post("/v1/me/appeal", json={"message": "Please."}, headers=bearer(again))
    assert (twice.status_code, twice.json()["error"]["code"]) == (409, "already_appealed")
    support = await api.post(
        "/v1/support", json={"topic": "safety", "message": "Help"}, headers=bearer(again)
    )
    assert support.status_code == 201

    # The appeal is upheld or overturned by staff (3.8); overturning gives back the previous status.
    async with AsyncSession(engine, expire_on_commit=False) as db:
        entry = await db.scalar(select(Appeal).where(Appeal.user_id == uuid.UUID(session["account"]["id"])))
        assert entry is not None
        await safety.decide_appeal(db, entry, overturn=True, staff_id=uuid.uuid4(), note="Reviewed.")
        await db.commit()
        with pytest.raises(Exception, match="already been decided"):
            await safety.decide_appeal(db, entry, overturn=False, staff_id=None, note=None)
    assert (await api.get("/v1/me", headers=bearer(again))).json()["status"] == "active"
    assert (await api.get("/v1/me/profile", headers=bearer(again))).status_code == 200
    assert (await api.get("/v1/me/restriction", headers=bearer(again))).json() == {"restriction": None}


async def test_an_upheld_appeal_keeps_the_restriction(api: AsyncClient, engine: AsyncEngine) -> None:
    session = await onboarded(api)
    await restrict(engine, session)
    await api.post("/v1/me/appeal", json={"message": "Sorry."}, headers=bearer(session))
    async with AsyncSession(engine, expire_on_commit=False) as db:
        entry = await db.scalar(select(Appeal).where(Appeal.user_id == uuid.UUID(session["account"]["id"])))
        assert entry is not None
        await safety.decide_appeal(db, entry, overturn=False, staff_id=uuid.uuid4(), note="Upheld.")
        await db.commit()
    body = (await api.get("/v1/me/restriction", headers=bearer(session))).json()["restriction"]
    assert (body["appeal"]["status"], body["appeal"]["decision_note"]) == ("upheld", "Upheld.")
    assert (await api.get("/v1/me/profile", headers=bearer(session))).status_code == 403


async def test_a_restriction_ends_on_time_and_cannot_be_doubled(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await onboarded(api)
    await restrict(engine, session, ends_in=timedelta(days=7))
    with pytest.raises(Exception, match="can't be restricted now"):
        await restrict(engine, session)
    async with AsyncSession(engine) as db:  # the end passes
        restriction = await db.scalar(
            select(Restriction).where(Restriction.user_id == uuid.UUID(session["account"]["id"]))
        )
        assert restriction is not None
        restriction.starts_at = utcnow() - timedelta(days=8)
        restriction.ends_at = utcnow() - timedelta(days=1)
        await db.commit()
    assert (await api.get("/v1/me", headers=bearer(session))).json()["status"] == "active"
    nothing = await api.post("/v1/me/appeal", json={"message": "x"}, headers=bearer(session))
    assert (nothing.status_code, nothing.json()["error"]["code"]) == (409, "not_restricted")


async def test_lifting_is_once_only_and_never_widens_a_later_status(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    """Lifting twice changes nothing the second time, and a person whose deletion was scheduled while
    restricted stays scheduled for deletion: lifting gives back at most the status they had."""
    session = await onboarded(api)
    user_id = uuid.UUID(session["account"]["id"])
    await restrict(engine, session)
    async with AsyncSession(engine, expire_on_commit=False) as db:
        restriction = await db.scalar(select(Restriction).where(Restriction.user_id == user_id))
        user = await db.get(User, user_id)
        assert restriction is not None
        assert user is not None
        user.status = AccountStatus.DELETION_PENDING
        await safety.lift(db, restriction, why="test")
        await db.commit()
        lifted_at = restriction.lifted_at
        assert lifted_at is not None
        await safety.lift(db, restriction, why="again")
        await db.commit()
        assert restriction.lifted_at == lifted_at
        assert restriction.lift_reason == "test"
        assert (await db.get(User, user_id)).status == AccountStatus.DELETION_PENDING  # type: ignore[union-attr]
        lifts = await db.scalars(
            select(AuditEvent).where(
                AuditEvent.action == "safety.restriction_lifted", AuditEvent.subject_id == user_id
            )
        )
        assert len(lifts.all()) == 1


# --- support --------------------------------------------------------------------------------------
async def test_support_requests_are_listed_validated_and_rate_limited(api: AsyncClient) -> None:
    session = await onboarded(api)
    first = await api.post(
        "/v1/support", json={"topic": "privacy", "message": "كيف أنزّل بياناتي؟"}, headers=bearer(session)
    )
    assert first.status_code == 201
    assert (first.json()["topic"], first.json()["status"]) == ("privacy", "open")
    for body in (
        {"topic": "privacy", "message": ""},
        {"topic": "billing", "message": "x"},
        {"topic": "other"},
    ):
        assert (await api.post("/v1/support", json=body, headers=bearer(session))).status_code == 422
    codes = [
        (
            await api.post("/v1/support", json={"topic": "other", "message": "x"}, headers=bearer(session))
        ).status_code
        for _ in range(safety.SUPPORT.limit)
    ]
    assert codes[-1] == 429
    assert len((await api.get("/v1/me/support", headers=bearer(session))).json()) == safety.SUPPORT.limit


# --- permissions ----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/v1/blocks"),
        # A fixed id: every pytest-xdist worker must collect the same test names.
        ("delete", "/v1/blocks/00000000-0000-4000-8000-000000000001"),
        ("get", "/v1/me/blocks"),
        ("post", "/v1/reports"),
        ("get", "/v1/me/reports"),
        ("get", "/v1/me/restriction"),
        ("post", "/v1/me/appeal"),
        ("post", "/v1/support"),
        ("get", "/v1/me/support"),
        ("post", "/v1/dev/fictional-people"),
    ],
)
async def test_safety_routes_need_a_signed_in_account(api: AsyncClient, method: str, path: str) -> None:
    response = await api.request(method, path, json={})
    assert response.status_code == 401


async def test_blocking_and_reporting_need_a_finished_onboarding(api: AsyncClient) -> None:
    from tests.support.accounts import register_and_verify

    session = await register_and_verify(api)
    for path, body in (
        ("/v1/blocks", {"user_id": str(uuid.uuid4())}),
        ("/v1/reports", {"user_id": str(uuid.uuid4()), "category": "spam"}),
        ("/v1/dev/fictional-people", None),
    ):
        response = await api.post(path, json=body, headers=bearer(session))
        assert (response.status_code, response.json()["error"]["code"]) == (403, "onboarding_required")
