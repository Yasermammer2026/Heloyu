"""The matching overview and the pause switches for staff (brief 4.7): aggregates only, small groups hidden,
fictional people left out, switches audited and effective at once. Real test Postgres, Redis and GoTrue."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu.core.config import Settings
from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.admin.matching import shown
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.introductions.models import MatchRequest
from heloyu.modules.staff.models import StaffRole
from heloyu.modules.switches.models import FeatureSwitch
from tests.integration.test_admin import SENSITIVE_KEYS, keys
from tests.integration.test_matching import matchable, uid
from tests.support.accounts import bearer
from tests.support.staff import staff_session

pytestmark = [pytest.mark.integration, pytest.mark.covers("admin", "staff", "introductions", "audit")]


@pytest.fixture
def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
async def redis(test_settings: Settings) -> Any:
    client = Redis.from_url(str(test_settings.redis_url))
    yield client
    await client.aclose()


@pytest.fixture(autouse=True)
async def leave_no_trace(sessions: async_sessionmaker[AsyncSession]) -> Any:
    """These tests make many matchable people and set the switches. Afterwards their people leave matching
    (ranking keeps the best 50, so they would crowd out the pairs later tests look for) and the switch rows
    go, so every later test starts with matching and AI help running, as on a new database."""
    async with sessions() as db:
        started = await db.scalar(select(func.now()))
    yield
    async with sessions() as db:
        await db.execute(
            update(User).where(User.created_at >= started).values(status=AccountStatus.RESTRICTED)
        )
        await db.execute(delete(FeatureSwitch))
        await db.commit()


async def only_these_wait(sessions: async_sessionmaker[AsyncSession], people: list[dict[str, Any]]) -> None:
    async with sessions() as db:
        await db.execute(
            update(MatchRequest)
            .where(MatchRequest.user_id.not_in([uid(who) for who in people]))
            .where(MatchRequest.state.in_(("waiting", "paused")))
            .values(state="cancelled", paused_reason=None)
        )
        await db.commit()


async def waiting(api: AsyncClient, count: int, format: str = "circle") -> list[dict[str, Any]]:
    people = [await matchable(api, formats=[format]) for _ in range(count)]
    for who in people:
        response = await api.post(f"/v1/me/matching/{format}/start", headers=bearer(who))
        assert response.status_code == 200, response.text
    return people


def test_small_groups_are_hidden_and_zero_is_shown() -> None:
    assert [shown(n) for n in (0, 1, 4, 5, 12)] == [0, None, None, 5, 12]


async def test_a_queue_of_four_is_hidden_and_five_is_shown_with_waiting_times(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings, sessions: async_sessionmaker[AsyncSession]
) -> None:
    ops = await staff_session(api, engine, test_settings, StaffRole.OPERATIONS)
    people = await waiting(api, 4)
    await only_these_wait(sessions, people)
    overview = (await api.get("/admin/v1/matching", headers=ops.headers)).json()
    circle = next(row for row in overview["queue"] if row["format"] == "circle")
    assert circle["waiting"] is None
    assert circle["median_wait_hours"] is None
    assert circle["p90_wait_hours"] is None
    partner = next(row for row in overview["queue"] if row["format"] == "partner")
    assert partner["waiting"] == 0

    people += await waiting(api, 1)
    await only_these_wait(sessions, people)
    overview = (await api.get("/admin/v1/matching", headers=ops.headers)).json()
    circle = next(row for row in overview["queue"] if row["format"] == "circle")
    assert circle["waiting"] == 5
    assert circle["median_wait_hours"] is not None
    assert circle["median_wait_hours"] >= 0
    assert circle["p90_wait_hours"] >= circle["median_wait_hours"]
    # Aggregates only: no ids, names, e-mails or profile fields anywhere.
    assert not keys(overview) & (SENSITIVE_KEYS | {"user_id", "email", "display_name", "id"})
    assert not any(str(uid(who)) in str(overview) for who in people)


async def test_fictional_people_are_left_out(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings, sessions: async_sessionmaker[AsyncSession]
) -> None:
    admin = await staff_session(api, engine, test_settings, StaffRole.ADMINISTRATOR)
    people = await waiting(api, 5)
    await only_these_wait(sessions, people)
    async with sessions() as db:
        await db.execute(update(User).where(User.id == uid(people[0])).values(is_fictional=True))
        await db.commit()
    overview = (await api.get("/admin/v1/matching", headers=admin.headers)).json()
    circle = next(row for row in overview["queue"] if row["format"] == "circle")
    assert circle["waiting"] is None  # four real people: hidden


async def test_every_role_sees_the_overview_but_only_operations_and_administrators_flip_switches(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    for role in StaffRole:
        member = await staff_session(api, engine, test_settings, role)
        assert (await api.get("/admin/v1/matching", headers=member.headers)).status_code == 200
        response = await api.put(
            "/admin/v1/switches/ai_profile", json={"paused": False}, headers=member.headers
        )
        allowed = role in (StaffRole.OPERATIONS, StaffRole.ADMINISTRATOR)
        assert response.status_code == (200 if allowed else 403), (role, response.text)
    someone = await matchable(api)
    assert (await api.get("/admin/v1/matching", headers=bearer(someone))).status_code in (401, 403)
    assert (await api.get("/admin/v1/matching")).status_code == 401


async def test_pausing_matching_stops_new_requests_at_once_and_is_audited(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    ops = await staff_session(api, engine, test_settings, StaffRole.OPERATIONS)
    lina = await matchable(api)
    try:
        response = await api.put(
            "/admin/v1/switches/matching", json={"paused": True, "reason": "incident"}, headers=ops.headers
        )
        assert response.status_code == 200
        assert {row["name"]: row["paused"] for row in response.json()} == {
            "ai_profile": False,
            "matching": True,
        }
        refused = await api.post("/v1/me/matching/partner/start", headers=bearer(lina))
        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "matching_unavailable"
        overview = (await api.get("/admin/v1/matching", headers=ops.headers)).json()
        assert {row["name"]: row["paused"] for row in overview["switches"]}["matching"] is True
        async with AsyncSession(engine) as db:
            event = await db.scalar(
                select(AuditEvent)
                .where(AuditEvent.action == "switch.changed", AuditEvent.actor_id == uuid.UUID(ops.member_id))
                .order_by(AuditEvent.occurred_at.desc())
            )
            assert event is not None
            assert event.details == {"name": "matching", "from": False, "to": True, "reason": "incident"}
    finally:
        resumed = await api.put("/admin/v1/switches/matching", json={"paused": False}, headers=ops.headers)
        assert resumed.status_code == 200
    assert (await api.post("/v1/me/matching/partner/start", headers=bearer(lina))).status_code == 200


async def test_pausing_ai_help_shows_in_the_overview(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings, redis: Redis
) -> None:
    admin = await staff_session(api, engine, test_settings, StaffRole.ADMINISTRATOR)
    try:
        await api.put("/admin/v1/switches/ai_profile", json={"paused": True}, headers=admin.headers)
        ai = (await api.get("/admin/v1/matching", headers=admin.headers)).json()["ai"]
        assert ai["paused"] is True
        assert ai["provider"] == "fake"
        assert ai["daily_cap"] > 0
        assert ai["calls_today"] is not None
    finally:
        await api.put("/admin/v1/switches/ai_profile", json={"paused": False}, headers=admin.headers)
    async with AsyncSession(engine) as db:
        row = await db.get(FeatureSwitch, "ai_profile")
        assert row is not None
        assert row.paused is False


async def test_unknown_switches_and_bad_bodies_are_refused(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    admin = await staff_session(api, engine, test_settings, StaffRole.ADMINISTRATOR)
    assert (
        await api.put("/admin/v1/switches/everything", json={"paused": True}, headers=admin.headers)
    ).status_code == 422
    assert (await api.put("/admin/v1/switches/matching", json={}, headers=admin.headers)).status_code == 422
    long = {"paused": False, "reason": "x" * 201}
    assert (await api.put("/admin/v1/switches/matching", json=long, headers=admin.headers)).status_code == 422


async def test_open_rooms_and_circle_seats_are_counted_only_when_large_enough(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    admin = await staff_session(api, engine, test_settings, StaffRole.ADMINISTRATOR)
    overview = (await api.get("/admin/v1/matching", headers=admin.headers)).json()
    circles = overview["circles"]
    for value in (circles["open"], circles["full"], circles["seats_filled"], overview["partners_open"]):
        assert value is None or value == 0 or value >= 5
    if circles["seats_filled"] is None:
        assert circles["seats_total"] is None
    for row in overview["introductions_7d"]:
        assert row["count"] is None or row["count"] == 0 or row["count"] >= 5
        assert row["key"].split(".")[0] in {"partner", "circle"}
