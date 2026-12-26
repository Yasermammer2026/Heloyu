"""Partner introductions against the real test database, Redis, GoTrue and Mailpit (4.4).

Acceptance (docs/phase-4-status.md, 4.4): one state machine; both people accept independently and the
first yes is never revealed; a decline never says who or why; every action is idempotent; expiry is
decided by server time when read or acted on; "Not now" and expiry keep a pair apart for the cooldown,
endings and blocks for ever; two expiries in a row pause gently; the final yes rechecks every filter
and opens the room in the same transaction; races on separate connections leave exactly one outcome;
blocks, restriction and deletion end what they must at once; photos and profile lines reach the other
person only through the introduction and their own tiers; the e-mail is content-free, after quiet
hours, sent once, and never for an introduction that has ended.

Other tests' people share this database, so tests that run a whole matching pass first stop everyone
else waiting (`only_these_wait`), and assertions are about these people only.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, time, timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu.core.config import Settings, get_settings
from heloyu.infrastructure.email import SmtpSender
from heloyu.infrastructure.models import utcnow
from heloyu.integrations.auth_provider import get_auth_provider
from heloyu.modules.accounts.models import User
from heloyu.modules.introductions import notices, service
from heloyu.modules.introductions.models import Introduction, MatchRequest, PairExclusion
from heloyu.modules.introductions.models import IntroductionParticipant as Participant
from heloyu.modules.introductions.relationships import Relationships
from heloyu.modules.matching import service as matching_service
from heloyu.modules.profiles.models import Preferences, UserSettings
from heloyu.modules.rooms.models import CloseGrant, Room, RoomMember
from heloyu.modules.safety import service as safety
from heloyu.modules.safety.models import ReportCategory
from heloyu.modules.switches.models import FeatureSwitch
from tests.integration.test_matching import matchable, uid
from tests.integration.test_photos import jpeg, upload
from tests.support.accounts import bearer
from tests.support.mailpit import messages_to

pytestmark = [
    pytest.mark.usefixtures("retire_new_people"),
    pytest.mark.integration,
    pytest.mark.covers("introductions", "matching", "safety", "privacy", "profiles"),
]

Person = dict[str, Any]


@pytest.fixture
async def redis(test_settings: Settings) -> AsyncIterator[Redis]:
    client = Redis.from_url(str(test_settings.redis_url))
    yield client
    await client.aclose()


@pytest.fixture
def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def pair(api: AsyncClient, **lina_preferences: Any) -> tuple[Person, Person]:
    """Two people who fit each other: Lina learns Arabic and speaks English, Omar the other way round."""
    lina = await matchable(api, **lina_preferences)
    omar = await matchable(api, learns="en", speaks=("ar",), timezone="Africa/Cairo")
    return lina, omar


async def wait(api: AsyncClient, who: Person, format: str = "partner") -> dict[str, Any]:
    response = await api.post(f"/v1/me/matching/{format}/start", headers=bearer(who))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


async def state(api: AsyncClient, who: Person, format: str = "partner") -> dict[str, Any]:
    response = await api.get("/v1/me/matching", headers=bearer(who))
    assert response.status_code == 200, response.text
    found: dict[str, Any] = next(item for item in response.json()["formats"] if item["format"] == format)
    return found


async def offer(
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    a: Person,
    b: Person,
    now: datetime | None = None,
) -> uuid.UUID:
    async with sessions() as db:
        introduction = await service.offer(db, redis, settings, uid(a), uid(b), now)
        assert introduction is not None
        await db.commit()
        return introduction.id


async def introduced(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    now: datetime | None = None,
    **lina_preferences: Any,
) -> tuple[Person, Person, uuid.UUID]:
    lina, omar = await pair(api, **lina_preferences)
    await wait(api, lina)
    await wait(api, omar)
    return lina, omar, await offer(sessions, redis, settings, lina, omar, now)


async def answer(api: AsyncClient, who: Person, introduction_id: uuid.UUID, verb: str) -> Any:
    return await api.post(f"/v1/introductions/{introduction_id}/{verb}", headers=bearer(who))


async def only_these_wait(sessions: async_sessionmaker[AsyncSession], *people: Person) -> None:
    """Stops every other test's request in this (isolated, per-worker) test database."""
    async with sessions() as db:
        await db.execute(
            update(MatchRequest)
            .where(MatchRequest.user_id.not_in([uid(who) for who in people]))
            .where(MatchRequest.state.in_(("waiting", "paused")))
            .values(state="cancelled", paused_reason=None)
        )
        await db.commit()


async def exclusion(engine: AsyncEngine, a: Person, b: Person) -> PairExclusion | None:
    low, high = sorted((uid(a), uid(b)))
    async with AsyncSession(engine) as db:
        return await db.get(PairExclusion, (low, high))


async def request_of(engine: AsyncEngine, who: Person, format: str = "partner") -> MatchRequest:
    async with AsyncSession(engine) as db:
        found = await db.scalar(
            select(MatchRequest)
            .where(MatchRequest.user_id == uid(who), MatchRequest.format == format)
            .order_by(MatchRequest.created_at.desc())
        )
        assert found is not None
        return found


# --- requests ---------------------------------------------------------------------------------------
async def test_asking_pausing_resuming_and_stopping_are_idempotent(api: AsyncClient) -> None:
    lina = await matchable(api)
    first = await wait(api, lina)
    again = await wait(api, lina)
    partner = next(item for item in again["formats"] if item["format"] == "partner")
    assert partner["state"] == "waiting"
    assert (
        partner["waiting_since"]
        == next(item for item in first["formats"] if item["format"] == "partner")["waiting_since"]
    )
    for _ in range(2):
        paused = await api.post("/v1/me/matching/partner/pause", headers=bearer(lina))
        assert paused.status_code == 200
        assert (await state(api, lina))["paused_reason"] == "self"
    resumed = await api.post("/v1/me/matching/partner/resume", headers=bearer(lina))
    assert resumed.status_code == 200
    assert (await state(api, lina))["state"] == "waiting"
    for _ in range(2):
        stopped = await api.post("/v1/me/matching/partner/cancel", headers=bearer(lina))
        assert stopped.status_code == 200
    assert (await state(api, lina))["state"] == "idle"


async def test_asking_needs_finished_onboarding_and_the_format_chosen(api: AsyncClient) -> None:
    partner_only = await matchable(api, formats=["partner"])
    refused = await api.post("/v1/me/matching/circle/start", headers=bearer(partner_only))
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "format_not_chosen"
    unknown = await api.post("/v1/me/matching/party/start", headers=bearer(partner_only))
    assert unknown.status_code == 422
    nonsense = await api.post("/v1/me/matching/partner/dance", headers=bearer(partner_only))
    assert nonsense.status_code == 422


async def test_matching_needs_a_signed_in_active_account(api: AsyncClient) -> None:
    for method, path in (
        ("GET", "/v1/me/matching"),
        ("POST", "/v1/me/matching/partner/start"),
        ("GET", f"/v1/introductions/{uuid.uuid4()}"),
        ("POST", f"/v1/introductions/{uuid.uuid4()}/accept"),
        ("POST", "/v1/me/partnership/end"),
    ):
        response = await api.request(method, path)
        assert response.status_code == 401, (method, path)


async def test_two_devices_asking_at_once_leave_one_request(
    api: AsyncClient, engine: AsyncEngine, sessions: async_sessionmaker[AsyncSession], redis: Redis
) -> None:
    lina = await matchable(api)

    async def ask() -> None:
        async with sessions() as db:
            await service.start(db, redis, uid(lina), "partner")
            await db.commit()

    await asyncio.gather(ask(), ask(), ask())
    async with AsyncSession(engine) as db:
        open_requests = (
            await db.scalars(
                select(MatchRequest).where(
                    MatchRequest.user_id == uid(lina), MatchRequest.state.in_(("waiting", "paused"))
                )
            )
        ).all()
    assert len(open_requests) == 1


async def test_the_server_setting_and_the_staff_switch_turn_introductions_off(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    lina = await matchable(api)
    from heloyu.main import create_app

    app = create_app()
    off = test_settings.model_copy(update={"matching_enabled": False})
    app.dependency_overrides[get_settings] = lambda: off
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as closed:
        refused = await closed.post("/v1/me/matching/partner/start", headers=bearer(lina))
        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "matching_unavailable"
        shown = await closed.get("/v1/me/matching", headers=bearer(lina))
        assert shown.json()["available"] is False
        # Stopping still works while matching is off: nobody is stuck waiting.
        assert (await closed.post("/v1/me/matching/partner/cancel", headers=bearer(lina))).status_code == 200

    async with AsyncSession(engine) as db:
        await db.merge(FeatureSwitch(name="matching", paused=True))
        await db.commit()
    try:
        paused = await api.post("/v1/me/matching/partner/start", headers=bearer(lina))
        assert paused.status_code == 409
        assert (await api.get("/v1/me/matching", headers=bearer(lina))).json()["available"] is False
    finally:
        async with AsyncSession(engine) as db:
            await db.merge(FeatureSwitch(name="matching", paused=False))
            await db.commit()


# --- a matching pass ---------------------------------------------------------------------------------
async def test_a_pass_introduces_two_waiting_people_who_fit(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar = await pair(api)
    stranger = await matchable(api)  # fits nobody here: also learns Arabic, speaks only English
    for who in (lina, omar, stranger):
        await wait(api, who)
    await only_these_wait(sessions, lina, omar, stranger)
    assert await service.run(sessions, redis, test_settings) == 1
    lina_now, omar_now = await state(api, lina), await state(api, omar)
    assert lina_now["introduction"] is not None
    assert lina_now["introduction"]["id"] == omar_now["introduction"]["id"]
    assert lina_now["introduction"]["my_response"] == "pending"
    assert (await state(api, stranger))["introduction"] is None
    # A second pass offers nothing more: both already have an open introduction.
    assert await service.run(sessions, redis, test_settings) == 0


async def test_a_pass_does_nothing_when_matching_is_off(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar = await pair(api)
    await wait(api, lina)
    await wait(api, omar)
    await only_these_wait(sessions, lina, omar)
    off = test_settings.model_copy(update={"matching_enabled": False})
    assert await service.run(sessions, redis, off) == 0
    assert (await state(api, lina))["introduction"] is None


async def test_nobody_fits_is_said_only_when_true_with_choices_that_could_help(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession]
) -> None:
    lonely = await matchable(
        api, learns="ar", speaks=("fr",), formats=["partner"], scope="country", home_country="IE"
    )
    await wait(api, lonely)
    now = await state(api, lonely)
    assert now["nobody_fits"] is True
    assert now["suggestions"] == ["widen_scope", "other_format", "language_waitlist"]
    lina, omar = await pair(api)
    await wait(api, lina)
    await wait(api, omar)
    fits = await state(api, lina)
    assert fits["nobody_fits"] is False
    assert fits["suggestions"] == []


# --- the introduction itself ---------------------------------------------------------------------------
async def test_each_sees_the_other_only_as_their_tiers_allow_and_outsiders_get_404(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    outsider = await matchable(api)
    seen = await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(lina))
    assert seen.status_code == 200
    body = seen.json()
    assert body["state"] == "offered"
    assert body["my_response"] == "pending"
    assert [person["user_id"] for person in body["people"]] == [str(uid(omar))]
    person = body["people"][0]
    fields = {line["field"] for line in person["lines"]}
    assert "days" not in fields  # Close by default: a match never sees it
    assert "age" not in fields  # Hidden by default
    assert person["photo_shown"] is False
    assert {fact["kind"] for fact in body["facts"]} >= {"each_others_language"}
    for key in ("score", "scores", "rules_version", "response", "their_response"):
        assert key not in body
    hidden = await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(outsider))
    assert hidden.status_code == 404
    missing = await api.get(f"/v1/introductions/{uuid.uuid4()}", headers=bearer(lina))
    assert missing.status_code == 404
    assert (await answer(api, outsider, introduction_id, "accept")).status_code == 404


async def test_the_first_yes_is_never_revealed_and_the_room_opens_on_the_second(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    first = await answer(api, lina, introduction_id, "accept")
    assert first.status_code == 200
    assert first.json()["state"] == "offered"
    assert first.json()["my_response"] == "accepted"
    assert first.json()["room_id"] is None
    # Omar sees exactly what he saw before Lina answered.
    omar_view = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(omar))).json()
    assert omar_view["state"] == "offered"
    assert omar_view["my_response"] == "pending"
    assert (await state(api, omar))["introduction"]["my_response"] == "pending"
    # The same yes again changes nothing.
    assert (await answer(api, lina, introduction_id, "accept")).status_code == 200
    second = await answer(api, omar, introduction_id, "accept")
    assert second.status_code == 200
    done = second.json()
    assert done["state"] == "accepted"
    assert done["room_id"] is not None
    for who in (lina, omar):
        now = await state(api, who)
        assert now["state"] == "matched"
        assert now["room"]["id"] == done["room_id"]
        assert now["introduction"] is None
        assert (await request_of(engine, who)).state == "matched"
    async with AsyncSession(engine) as db:
        room = await db.get(Room, uuid.UUID(done["room_id"]))
        assert room is not None
        assert room.kind == "partner"
        assert room.introduction_id == introduction_id
        members = set(await db.scalars(select(RoomMember.user_id).where(RoomMember.room_id == room.id)))
        assert members == {uid(lina), uid(omar)}
    # Answering after it closed: the same yes is fine, a change of mind is refused.
    assert (await answer(api, omar, introduction_id, "accept")).status_code == 200
    late = await answer(api, omar, introduction_id, "decline")
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "introduction_closed"


async def test_not_now_tells_nobody_who_or_why_and_keeps_both_places(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    waited = {who["email"]: (await request_of(engine, who)).waiting_since for who in (lina, omar)}
    await answer(api, lina, introduction_id, "accept")
    declined = await answer(api, omar, introduction_id, "decline")
    assert declined.status_code == 200
    assert declined.json()["state"] == "declined"
    assert (await answer(api, omar, introduction_id, "decline")).status_code == 200  # idempotent
    lina_view = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(lina))).json()
    assert lina_view["state"] == "declined"
    assert lina_view["people"] == []  # the introduction ended: no profile any more
    assert "declined_by" not in lina_view
    for who in (lina, omar):
        now = await state(api, who)
        assert now["state"] == "waiting"
        assert now["introduction"] is None
        assert (await request_of(engine, who)).waiting_since == waited[who["email"]]
    kept_apart = await exclusion(engine, lina, omar)
    assert kept_apart is not None
    assert kept_apart.reason == "not_now"
    assert kept_apart.until is not None
    assert kept_apart.until > utcnow() + timedelta(days=test_settings.introduction_cooldown_days - 1)
    # The cooldown holds in every pass.
    await only_these_wait(sessions, lina, omar)
    assert await service.run(sessions, redis, test_settings) == 0
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(lina), uid(omar)) is None


async def test_expiry_is_decided_by_server_time_when_read(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    long_ago = utcnow() - timedelta(hours=test_settings.introduction_ttl_hours + 1)
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings, now=long_ago)
    now = await state(api, lina)  # reading is enough: no sweep ran
    assert now["introduction"] is None
    assert now["state"] == "waiting"
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "expired"
    kept_apart = await exclusion(engine, lina, omar)
    assert kept_apart is not None
    assert kept_apart.reason == "expired"
    assert (await request_of(engine, lina)).expiries_in_a_row == 1


async def test_answering_too_late_is_refused_and_the_expiry_stands(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    long_ago = utcnow() - timedelta(hours=test_settings.introduction_ttl_hours + 1)
    lina, _, introduction_id = await introduced(api, sessions, redis, test_settings, now=long_ago)
    late = await answer(api, lina, introduction_id, "accept")
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "introduction_expired"
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "expired"
    assert (await request_of(engine, lina)).expiries_in_a_row == 0  # an answer, even late, is not silence


async def test_two_expiries_in_a_row_pause_gently_and_an_answer_resets_the_count(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    long_ago = utcnow() - timedelta(hours=test_settings.introduction_ttl_hours + 1)
    quiet, first, introduction_id = await introduced(api, sessions, redis, test_settings, now=long_ago)
    await answer(api, first, introduction_id, "accept")  # too late: refused, but it counts as an answer
    second = await matchable(api, learns="en", speaks=("ar",))
    await wait(api, second)
    await offer(sessions, redis, test_settings, quiet, second, now=long_ago)
    async with sessions() as db:
        assert await service.sweep(db, test_settings) >= 1
    paused = await state(api, quiet)
    assert paused["state"] == "paused"
    assert paused["paused_reason"] == "expired_twice"
    assert (await request_of(engine, second)).state == "waiting"  # one expiry: still waiting
    assert (await request_of(engine, first)).expiries_in_a_row == 0
    await api.post("/v1/me/matching/partner/resume", headers=bearer(quiet))
    resumed = await request_of(engine, quiet)
    assert (resumed.state, resumed.expiries_in_a_row) == ("waiting", 0)


async def test_the_final_yes_rechecks_every_filter_and_cancels_if_one_fails(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    await answer(api, lina, introduction_id, "accept")
    # Lina now asks for women only; Omar has no gender saved, so they no longer fit.
    changed = await api.put(
        "/v1/me/preferences",
        json={
            "interests": ["food"],
            "modes": ["text"],
            "formats": ["partner", "circle"],
            "usually_free": ["evenings"],
            "comfortable_with": "women",
            "scope": "world",
            "timezone": "Europe/Dublin",
            "gender": "woman",
        },
        headers=bearer(lina),
    )
    assert changed.status_code == 200, changed.text
    last = await answer(api, omar, introduction_id, "accept")
    assert last.status_code == 200
    assert last.json()["state"] == "cancelled"
    assert last.json()["room_id"] is None
    async with AsyncSession(engine) as db:
        assert await db.scalar(select(Room).where(Room.introduction_id == introduction_id)) is None
    assert (await state(api, omar))["state"] == "waiting"


# --- races on separate connections ----------------------------------------------------------------------
async def test_two_final_yeses_at_once_open_exactly_one_room(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)

    async def yes(who: Person) -> None:
        async with sessions() as db:
            await service.respond(db, redis, test_settings, uid(who), introduction_id, True)
            await db.commit()

    await asyncio.gather(yes(lina), yes(omar))
    async with AsyncSession(engine) as db:
        rooms = (await db.scalars(select(Room).where(Room.introduction_id == introduction_id))).all()
        row = await db.get(Introduction, introduction_id)
    assert len(rooms) == 1
    assert row is not None
    assert row.state == "accepted"


async def test_yes_and_not_now_at_once_end_one_way_only(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)

    async def respond(who: Person, accept: bool) -> None:
        async with sessions() as db:
            await service.respond(db, redis, test_settings, uid(who), introduction_id, accept)
            await db.commit()

    await asyncio.gather(respond(lina, True), respond(omar, False))
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        rooms = (await db.scalars(select(Room).where(Room.introduction_id == introduction_id))).all()
    assert row is not None
    assert row.state == "declined"
    assert rooms == []


async def test_one_person_is_never_offered_two_partners_at_once(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",))
    sami = await matchable(api, learns="en", speaks=("ar",))
    for who in (lina, omar, sami):
        await wait(api, who)

    async def try_offer(other: Person) -> bool:
        async with sessions() as db:
            made = await service.offer(db, redis, test_settings, uid(lina), uid(other))
            await db.commit()
            return made is not None

    outcomes = await asyncio.gather(try_offer(omar), try_offer(sami))
    assert sorted(outcomes) == [False, True]
    async with AsyncSession(engine) as db:
        open_rows = (
            await db.scalars(select(Participant).where(Participant.user_id == uid(lina), Participant.open))
        ).all()
    assert len(open_rows) == 1


# --- endings, blocks, restriction, deletion ---------------------------------------------------------------
async def partners(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, settings: Settings
) -> tuple[Person, Person, uuid.UUID]:
    lina, omar, introduction_id = await introduced(api, sessions, redis, settings)
    await answer(api, lina, introduction_id, "accept")
    room_id = (await answer(api, omar, introduction_id, "accept")).json()["room_id"]
    return lina, omar, uuid.UUID(room_id)


async def test_ending_a_partnership_closes_the_room_and_they_never_meet_again(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    for _ in range(2):  # ending nothing is not an error
        ended = await api.post("/v1/me/partnership/end", headers=bearer(lina))
        assert ended.status_code == 204
    async with AsyncSession(engine) as db:
        room = await db.get(Room, room_id)
        assert room is not None
        assert room.closed_at is not None
        reasons = set(await db.scalars(select(RoomMember.left_reason).where(RoomMember.room_id == room_id)))
    assert reasons == {"ended"}
    kept_apart = await exclusion(engine, lina, omar)
    assert kept_apart is not None
    assert (kept_apart.reason, kept_apart.until) == ("ended", None)
    for who in (lina, omar):
        assert (await state(api, who))["state"] == "idle"
        await wait(api, who)  # either may ask for someone new
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(lina), uid(omar)) is None


async def test_a_block_cancels_the_open_introduction_at_once_and_unblocking_restores_nothing(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    await answer(api, omar, introduction_id, "accept")
    blocked = await api.post("/v1/blocks", json={"user_id": str(uid(omar))}, headers=bearer(lina))
    assert blocked.status_code == 204
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "cancelled"
    view = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(omar))).json()
    assert view["people"] == []
    assert (await answer(api, omar, introduction_id, "accept")).status_code == 200  # same answer: no-op
    kept_apart = await exclusion(engine, lina, omar)
    assert kept_apart is not None
    assert (kept_apart.reason, kept_apart.until) == ("blocked", None)
    assert (await api.delete(f"/v1/blocks/{uid(omar)}", headers=bearer(lina))).status_code == 204
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(lina), uid(omar)) is None


async def test_a_block_ends_the_partnership_and_close_access_in_the_same_transaction(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    async with AsyncSession(engine) as db:
        db.add(CloseGrant(owner_id=uid(omar), viewer_id=uid(lina)))
        await db.commit()
        assert await Relationships(db).relationship(uid(omar), uid(lina)) == "close"
    blocked = await api.post("/v1/blocks", json={"user_id": str(uid(lina))}, headers=bearer(omar))
    assert blocked.status_code == 204
    async with AsyncSession(engine) as db:
        room = await db.get(Room, room_id)
        assert room is not None
        assert room.closed_at is not None
        reasons = set(await db.scalars(select(RoomMember.left_reason).where(RoomMember.room_id == room_id)))
        grants = (await db.scalars(select(CloseGrant).where(CloseGrant.owner_id == uid(omar)))).all()
        relationships = Relationships(db)
        assert await relationships.relationship(uid(omar), uid(lina)) == "none"
        assert await relationships.blocked(uid(omar), uid(lina)) is True
    assert reasons == {"blocked"}
    assert all(grant.revoked_at is not None for grant in grants)
    for who in (lina, omar):
        assert (await state(api, who))["state"] == "idle"


async def test_asking_for_deletion_ends_open_introductions_and_the_other_keeps_their_place(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    asked = await api.post("/v1/me/deletion", json={"confirm": True}, headers=bearer(lina))
    assert asked.status_code == 202
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "cancelled"
        lina_open = await db.scalar(
            select(MatchRequest).where(
                MatchRequest.user_id == uid(lina), MatchRequest.state.in_(("waiting", "paused"))
            )
        )
    assert lina_open is None
    assert (await state(api, omar))["state"] == "waiting"


async def test_completing_a_deletion_closes_partner_rooms_and_removes_matching_rows(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    async with AsyncSession(engine) as db:
        await service.on_deletion(db, uid(lina))
        await db.commit()
        room = await db.get(Room, room_id)
        assert room is not None
        assert room.closed_at is not None
        member = await db.get(RoomMember, (room_id, uid(omar)))
        assert member is not None
        assert member.left_reason == "deleted"
    assert (await state(api, omar))["state"] == "idle"


async def test_a_restriction_withdraws_someone_from_matching(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    from heloyu.modules.accounts.models import User
    from heloyu.modules.safety import service as safety
    from heloyu.modules.safety.models import ReportCategory

    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    async with AsyncSession(engine) as db:
        user = await db.get(User, uid(omar))
        assert user is not None
        await safety.restrict(
            db, user, reason=ReportCategory.HARASSMENT, message=None, ends_at=None, staff_id=None
        )
        await db.commit()
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "cancelled"
    assert (await state(api, lina))["state"] == "waiting"


# --- relationships and photos -----------------------------------------------------------------------------
async def test_relationships_come_from_real_introductions_and_rooms(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar = await pair(api)
    async with AsyncSession(engine) as db:
        relationships = Relationships(db)
        assert await relationships.relationship(uid(lina), uid(lina)) == "self"
        assert await relationships.relationship(uid(lina), uid(omar)) == "none"
        assert await relationships.blocked(uid(lina), uid(lina)) is False
    await wait(api, lina)
    await wait(api, omar)
    introduction_id = await offer(sessions, redis, test_settings, lina, omar)
    async with AsyncSession(engine) as db:
        assert await Relationships(db).relationship(uid(lina), uid(omar)) == "match"
    await answer(api, lina, introduction_id, "decline")
    async with AsyncSession(engine) as db:
        assert await Relationships(db).relationship(uid(lina), uid(omar)) == "none"


async def test_a_photo_is_served_only_through_the_introduction_and_the_owners_tier(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    outsider = await matchable(api)
    assert (await upload(api, omar, jpeg())).status_code == 200
    path = f"/v1/introductions/{introduction_id}/people/{uid(omar)}/photo"
    assert (await api.get(path, headers=bearer(lina))).status_code == 404  # Hidden by default
    shown = await api.put("/v1/me/visibility/photo", json={"visibility": "matches"}, headers=bearer(omar))
    assert shown.status_code in (200, 204), shown.text
    served = await api.get(path, headers=bearer(lina))
    assert served.status_code == 200
    assert served.headers["cache-control"] == "private, no-store"
    assert served.headers["content-type"] == "image/webp"
    assert (await api.get(path, headers=bearer(outsider))).status_code == 404
    own = f"/v1/introductions/{introduction_id}/people/{uid(lina)}/photo"
    assert (await api.get(own, headers=bearer(lina))).status_code == 404  # their own goes via /v1/me/photo
    other = f"/v1/introductions/{introduction_id}/people/{uid(outsider)}/photo"
    assert (await api.get(other, headers=bearer(lina))).status_code == 404
    await answer(api, lina, introduction_id, "decline")
    assert (await api.get(path, headers=bearer(lina))).status_code == 404  # ended: nothing more


# --- the e-mail ---------------------------------------------------------------------------------------
async def quiet_hours(
    api: AsyncClient, who: Person, enabled: bool, start: str = "22:00", end: str = "08:00"
) -> None:
    response = await api.patch(
        "/v1/me/settings",
        json={"quiet_hours": {"enabled": enabled, "start": start, "end": end}},
        headers=bearer(who),
    )
    assert response.status_code == 200, response.text


async def send(engine: AsyncEngine, settings: Settings, now: datetime) -> int:
    provider = get_auth_provider()
    try:
        return await notices.send_due(async_sessionmaker(engine), provider, SmtpSender(settings), now)
    finally:
        await provider.aclose()


async def test_the_email_is_content_free_and_sent_once(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar = await pair(api)
    for who in (lina, omar):
        await quiet_hours(api, who, False)
        await wait(api, who)
    now = utcnow()
    await offer(sessions, redis, test_settings, lina, omar, now)
    assert await send(engine, test_settings, now) >= 2
    await send(engine, test_settings, now + timedelta(minutes=5))  # nothing new
    await asyncio.sleep(0.5)
    mails = await messages_to(lina["email"])
    hellos = [mail for mail in mails if mail.subject == "Someone would like to say hello"]
    assert len(hellos) == 1
    text = hellos[0].text + hellos[0].html
    for leak in ("Omar", "Arabic", "Cairo", "Egypt", str(uid(omar))):
        assert leak not in text


async def test_an_email_due_now_goes_even_if_the_clock_stepped_back(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """Regression (flaky `test_the_worker_tasks_expire_offer_and_notify`): WSL2 steps the wall clock back by
    up to a second. An email due "now" at the offer must still go when the sender's clock reads a moment
    earlier, instead of waiting for the next pass."""
    lina, omar = await pair(api)
    for who in (lina, omar):
        await quiet_hours(api, who, False)
        await wait(api, who)
    now = utcnow()
    await offer(sessions, redis, test_settings, lina, omar, now)
    assert await send(engine, test_settings, now - timedelta(seconds=1)) >= 2


async def test_quiet_hours_delay_the_email_and_switching_it_off_stops_it(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar = await pair(api)  # Lina in Dublin (UTC in winter), Omar in Cairo
    await quiet_hours(api, lina, True, "22:00", "08:00")
    off = await api.patch(
        "/v1/me/settings",
        json={
            "notifications": {
                "partner_messages": True,
                "circle_replies": True,
                "gathering_reminders": True,
                "reading_nudges": False,
                "new_introductions": False,
            }
        },
        headers=bearer(omar),
    )
    assert off.status_code == 200, off.text
    await wait(api, lina)
    await wait(api, omar)
    late_evening = datetime(2026, 12, 22, 23, 30, tzinfo=UTC)
    introduction_id = await offer(sessions, redis, test_settings, lina, omar, late_evening)
    async with AsyncSession(engine) as db:
        rows = {
            row.user_id: row
            for row in await db.scalars(
                select(Participant).where(Participant.introduction_id == introduction_id)
            )
        }
    assert rows[uid(lina)].notify_after == datetime(2026, 12, 23, 8, 0, tzinfo=UTC)
    assert rows[uid(omar)].notify_after is None  # turned off: never sent


async def test_no_email_for_an_introduction_that_ended_before_it_was_due(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar = await pair(api)
    for who in (lina, omar):
        await quiet_hours(api, who, False)
        await wait(api, who)
    now = utcnow()
    introduction_id = await offer(sessions, redis, test_settings, lina, omar, now)
    await answer(api, omar, introduction_id, "decline")
    await send(engine, test_settings, now + timedelta(minutes=1))
    async with AsyncSession(engine) as db:
        sent = (
            await db.scalars(
                select(Participant.notified_at).where(Participant.introduction_id == introduction_id)
            )
        ).all()
    assert sent == [None, None]


async def test_the_quiet_hours_rule_handles_daytime_windows_and_unknown_zones(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    lina = await matchable(api)
    await quiet_hours(api, lina, True, "13:00", "15:00")
    async with AsyncSession(engine) as db:  # a zone that stopped existing after it was saved
        await db.execute(
            update(Preferences).where(Preferences.user_id == uid(lina)).values(timezone="Gone/Zone")
        )
        await db.commit()
        at = datetime(2026, 12, 22, 14, 0, tzinfo=UTC)
        assert await service._quiet_until(db, uid(lina), at) == datetime(2026, 12, 22, 15, 0, tzinfo=UTC)
        before = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)
        assert await service._quiet_until(db, uid(lina), before) == before
        settings_row = await db.get(UserSettings, uid(lina))
        assert settings_row is not None
        assert settings_row.quiet_start == time(13, 0)


# --- the edges: every branch and denial path (AGENTS.md rule 15) ------------------------------------
def test_a_closed_introduction_never_moves_again() -> None:
    from heloyu.core.errors import AppError

    for closed in ("accepted", "declined", "expired", "cancelled"):
        row = Introduction(state=closed)
        for target in ("offered", "accepted", "declined", "expired", "cancelled"):
            with pytest.raises(AppError) as raised:
                service._move(row, target, utcnow())
            assert raised.value.code == "introduction_closed"


async def test_asking_before_onboarding_is_refused(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis
) -> None:
    from heloyu.core.errors import AppError
    from tests.support.accounts import register_and_verify

    early = await register_and_verify(api)
    refused = await api.post("/v1/me/matching/partner/start", headers=bearer(early))
    assert refused.status_code == 403  # not active yet: the route itself refuses
    async with sessions() as db:
        with pytest.raises(AppError) as raised:
            await service.start(db, redis, uid(early), "partner")
    assert raised.value.code == "onboarding_unfinished"


async def test_stopping_cancels_the_open_introduction_and_the_other_keeps_waiting(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    assert (await api.post("/v1/me/matching/partner/cancel", headers=bearer(lina))).status_code == 200
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "cancelled"
    assert (await state(api, lina))["state"] == "idle"
    assert (await state(api, omar))["state"] == "waiting"
    assert await exclusion(engine, lina, omar) is None  # stopping is no judgement of anyone


async def test_an_offer_needs_both_still_waiting_and_the_database_backs_the_one_open_rule(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lina, omar = await pair(api)
    await wait(api, lina)
    async with sessions() as db:  # Omar never asked
        assert await service.offer(db, redis, test_settings, uid(lina), uid(omar)) is None
    await wait(api, omar)
    sami = await matchable(api, learns="en", speaks=("ar",))
    await wait(api, sami)
    await offer(sessions, redis, test_settings, lina, omar)

    async def fits(*_: Any, **__: Any) -> None:  # pretend the recheck missed it: the index still holds
        return None

    monkeypatch.setattr(matching_service, "recheck", fits)
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(lina), uid(sami)) is None


async def test_a_pass_skips_people_nobody_fits_and_people_already_offered(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lonely = await matchable(api, learns="ar", speaks=("fr",))
    lina, omar = await pair(api)
    for who in (lonely, lina, omar):
        await wait(api, who)
    await only_these_wait(sessions, lonely, lina, omar)
    await offer(sessions, redis, test_settings, lina, omar)
    assert await service.run(sessions, redis, test_settings) == 0
    assert (await state(api, lonely))["introduction"] is None


async def test_never_always_wins_over_a_cooldown_and_a_longer_cooldown_over_a_shorter(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    lina, omar = await pair(api)
    soon, later = utcnow() + timedelta(days=10), utcnow() + timedelta(days=100)
    async with AsyncSession(engine) as db:
        await service.exclude(db, uid(lina), uid(omar), "expired", later)
        await service.exclude(db, uid(omar), uid(lina), "not_now", soon)  # shorter: ignored
        await db.commit()
    kept = await exclusion(engine, lina, omar)
    assert kept is not None
    assert (kept.reason, kept.until) == ("expired", later)
    async with AsyncSession(engine) as db:
        await service.exclude(db, uid(lina), uid(omar), "blocked", None)
        await service.exclude(db, uid(lina), uid(omar), "not_now", later)  # never stays never
        await db.commit()
    kept = await exclusion(engine, lina, omar)
    assert kept is not None
    assert (kept.reason, kept.until) == ("blocked", None)


async def test_blocking_someone_else_leaves_an_unrelated_introduction_alone(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, _, introduction_id = await introduced(api, sessions, redis, test_settings)
    other = await matchable(api)
    assert (
        await api.post("/v1/blocks", json={"user_id": str(uid(other))}, headers=bearer(lina))
    ).status_code == 204
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "offered"


async def test_an_expiry_skips_anyone_whose_request_already_stopped(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    long_ago = utcnow() - timedelta(hours=test_settings.introduction_ttl_hours + 1)
    lina, omar, _ = await introduced(api, sessions, redis, test_settings, now=long_ago)
    async with AsyncSession(engine) as db:
        await db.execute(
            update(MatchRequest).where(MatchRequest.user_id == uid(lina)).values(state="cancelled")
        )
        await db.commit()
    async with sessions() as db:
        assert await service.sweep(db, test_settings) >= 1
    assert (await request_of(engine, omar)).expiries_in_a_row == 1
    assert (await request_of(engine, lina)).expiries_in_a_row == 0


async def test_rooms_close_once_and_a_deleted_circle_member_leaves_the_circle_open(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    from heloyu.modules.languages.models import Language

    people = [await matchable(api) for _ in range(3)]
    async with AsyncSession(engine) as db:
        arabic = await db.scalar(select(Language.id).where(Language.code == "ar"))
        assert arabic is not None
        room = Room(kind="circle", language_id=arabic, capacity=5)
        db.add(room)
        await db.flush()
        for who in people:
            db.add(RoomMember(room_id=room.id, user_id=uid(who), kind="circle"))
        await db.commit()
        await service.on_deletion(db, uid(people[0]))
        await db.commit()
        await db.refresh(room)
        assert room.closed_at is None
        gone = await db.get(RoomMember, (room.id, uid(people[0])))
        assert gone is not None
        assert gone.left_reason == "deleted"
        now = utcnow()
        await service.close_room(db, room.id, "removed", now)
        await service.close_room(db, room.id, "left", now + timedelta(minutes=1))  # already closed
        await service.close_room(db, uuid.uuid4(), "left", now)  # no such room
        await db.commit()
        await db.refresh(room)
        assert room.closed_at == now
        reasons = set(await db.scalars(select(RoomMember.left_reason).where(RoomMember.room_id == room.id)))
    assert reasons == {"deleted", "removed"}


async def test_a_photo_tier_that_allows_it_without_a_photo_is_still_404(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    from heloyu.infrastructure.storage import get_storage
    from heloyu.modules.media.models import MediaObject

    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    await api.put("/v1/me/visibility/photo", json={"visibility": "matches"}, headers=bearer(omar))
    path = f"/v1/introductions/{introduction_id}/people/{uid(omar)}/photo"
    assert (await api.get(path, headers=bearer(lina))).status_code == 404  # no photo at all
    assert (await upload(api, omar, jpeg())).status_code == 200
    async with sessions() as db:
        key = await db.scalar(
            select(MediaObject.storage_key).where(
                MediaObject.owner_id == uid(omar), MediaObject.deleted_at.is_(None)
            )
        )
    assert key is not None
    await get_storage().delete(key)  # the stored object went missing
    assert (await api.get(path, headers=bearer(lina))).status_code == 404


class _Provider:
    """Stands in for the auth server (an external dependency) failing or returning no address."""

    def __init__(self, behaviour: str) -> None:
        self.behaviour = behaviour

    async def get_user(self, subject: str) -> Any:
        from heloyu.integrations.auth_provider import AuthProviderUnavailableError

        if self.behaviour == "down":
            raise AuthProviderUnavailableError("auth server down")

        class _User:
            email = None

        return _User()


async def test_no_email_when_the_auth_server_is_down_or_has_no_address_or_it_was_turned_off(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    for behaviour in ("down", "no_address", "turned_off"):
        lina, omar = await pair(api)
        for who in (lina, omar):
            await quiet_hours(api, who, False)
            await wait(api, who)
        now = utcnow()
        await offer(sessions, redis, test_settings, lina, omar, now)
        if behaviour == "turned_off":  # after the offer, before the e-mail went
            async with AsyncSession(engine) as db:
                await db.execute(
                    update(UserSettings)
                    .where(UserSettings.user_id.in_([uid(lina), uid(omar)]))
                    .values(notify_new_introductions=False)
                )
                await db.commit()
        sent = await notices.send_due(
            async_sessionmaker(engine),
            _Provider(behaviour),  # type: ignore[arg-type]
            SmtpSender(test_settings),
            now,
        )
        assert sent == 0, behaviour
    async with sessions() as db:  # nothing left to claim
        assert await notices.send_due(sessions, _Provider("down"), SmtpSender(test_settings), utcnow()) == 0  # type: ignore[arg-type]


async def test_the_worker_tasks_expire_offer_and_notify(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from heloyu.modules.introductions import tasks

    monkeypatch.setattr(tasks, "get_settings", lambda: test_settings)
    lina, omar = await pair(api)
    for who in (lina, omar):
        await quiet_hours(api, who, False)
        await wait(api, who)
    await only_these_wait(sessions, lina, omar)
    # Celery runs each task in a thread with no event loop, as here.
    done = await asyncio.to_thread(lambda: tasks.match.apply().get())
    assert done["offered"] == 1
    assert (await state(api, lina))["introduction"] is not None
    assert await asyncio.to_thread(lambda: tasks.notify.apply().get()) >= 2
    async with AsyncSession(engine) as db:
        await db.merge(FeatureSwitch(name="matching", paused=True))
        await db.commit()
    try:
        paused = await asyncio.to_thread(lambda: tasks.match.apply().get())
        assert paused["offered"] == 0
    finally:
        async with AsyncSession(engine) as db:
            await db.merge(FeatureSwitch(name="matching", paused=False))
            await db.commit()


# --- your hello ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("write me at lina@example.com", "contact_details"),
        ("find me on www.example.org", "contact_details"),
        ("call +353 87 123 4567", "contact_details"),
        ("my insta is @lina_d", "contact_details"),
        ("x" * 141, "too_long"),
        ("hi\u202ethere", "hidden_characters"),
    ],
)
async def test_a_hello_with_contact_details_or_too_long_is_refused_kindly(
    api: AsyncClient, text: str, code: str
) -> None:
    lina = await matchable(api)
    refused = await api.put("/v1/me/hello", json={"text": text}, headers=bearer(lina))
    assert refused.status_code == 422
    assert refused.json()["error"]["fields"]["text"] == [code]
    assert (await api.get("/v1/me/hello", headers=bearer(lina))).json() == {"text": None}


async def test_a_hello_is_tidied_kept_in_arabic_and_removed_when_empty(api: AsyncClient) -> None:
    lina = await matchable(api)
    saved = await api.put("/v1/me/hello", json={"text": "  مرحبًا،   أحب الطبخ  "}, headers=bearer(lina))
    assert saved.status_code == 200
    assert saved.json() == {"text": "مرحبًا، أحب الطبخ"}
    exactly = "\u0647" * 140  # Arabic heh: 140 characters is allowed
    assert (await api.put("/v1/me/hello", json={"text": exactly}, headers=bearer(lina))).json()[
        "text"
    ] == exactly
    for empty in ("   ", None):
        cleared = await api.put("/v1/me/hello", json={"text": empty}, headers=bearer(lina))
        assert cleared.json() == {"text": None}
    early = await api.put("/v1/me/hello", json={"text": "hi"})
    assert early.status_code == 401


async def test_the_hello_reaches_only_people_in_a_current_introduction(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    await api.put("/v1/me/hello", json={"text": "I cook and talk too much"}, headers=bearer(omar))
    seen = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(lina))).json()
    assert seen["people"][0]["hello"] == "I cook and talk too much"
    await answer(api, lina, introduction_id, "decline")
    after = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(lina))).json()
    assert after["people"] == []


async def test_saving_a_hello_needs_a_profile(engine: AsyncEngine) -> None:
    from heloyu.core.errors import AppError
    from heloyu.modules.introductions import hello

    async with AsyncSession(engine) as db:
        with pytest.raises(AppError) as raised:
            await hello.save(db, uuid.uuid4(), "hi")
    assert raised.value.fields == {"text": ["onboarding_unfinished"]}


async def test_taking_back_a_hello_is_invisible_to_the_other_and_idempotent(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    before = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(omar))).json()
    await answer(api, lina, introduction_id, "accept")
    for _ in range(2):
        back = await answer(api, lina, introduction_id, "withdraw")
        assert back.status_code == 200
        assert back.json()["my_response"] == "pending"
        assert back.json()["state"] == "offered"
    after = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(omar))).json()
    assert after == before
    # Omar's yes alone doesn't open a room now.
    assert (await answer(api, omar, introduction_id, "accept")).json()["state"] == "offered"
    await answer(api, lina, introduction_id, "decline")
    closed = await answer(api, lina, introduction_id, "withdraw")
    assert closed.status_code == 409
    assert closed.json()["error"]["code"] == "introduction_closed"


async def test_taking_back_too_late_is_refused_and_the_expiry_stands(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    long_ago = utcnow() - timedelta(hours=test_settings.introduction_ttl_hours + 1)
    lina, _, introduction_id = await introduced(api, sessions, redis, test_settings, now=long_ago)
    late = await answer(api, lina, introduction_id, "withdraw")
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "introduction_expired"
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "expired"


async def test_a_pass_moves_on_when_every_candidate_is_already_taken(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lina, omar = await pair(api)
    await wait(api, lina)
    await wait(api, omar)
    await only_these_wait(sessions, lina, omar)

    async def taken(*_: Any, **__: Any) -> None:  # someone else got them a moment ago
        return None

    monkeypatch.setattr(service, "offer", taken)
    assert await service.run(sessions, redis, test_settings) == 0


async def test_quiet_hours_apply_by_default_to_someone_who_never_opened_settings(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """Regression: with no settings row yet, the e-mail ignored the default quiet hours (22:00 to 08:00)
    and could arrive in the middle of the night."""
    lina, omar = await pair(api)  # neither has a settings row: nobody opened Settings
    async with AsyncSession(engine) as db:
        assert await db.get(UserSettings, uid(lina)) is None
    await wait(api, lina)
    await wait(api, omar)
    late_evening = datetime(2026, 12, 22, 23, 30, tzinfo=UTC)  # 23:30 in Dublin, 01:30 in Cairo
    introduction_id = await offer(sessions, redis, test_settings, lina, omar, late_evening)
    async with AsyncSession(engine) as db:
        rows = {
            row.user_id: row.notify_after
            for row in await db.scalars(
                select(Participant).where(Participant.introduction_id == introduction_id)
            )
        }
    assert rows[uid(lina)] == datetime(2026, 12, 23, 8, 0, tzinfo=UTC)
    assert rows[uid(omar)] == datetime(2026, 12, 23, 6, 0, tzinfo=UTC)  # 08:00 in Cairo


# --- CIR-09: facts are recomputed on every read and never outlive the relationship -----------------------
def preferences(interests: list[str], **more: Any) -> dict[str, Any]:
    """The full preferences body `matchable` uses, with these interests."""
    return {
        "gender": "prefer_not",
        "interests": interests,
        "modes": ["text"],
        "formats": ["partner", "circle"],
        "usually_free": ["evenings"],
        "timezone": "Europe/Dublin",
        **more,
    }


def kinds(body: dict[str, Any]) -> list[tuple[str, str | None]]:
    return [(fact["kind"], fact["value"]) for fact in body["facts"]]


async def facts_seen(
    api: AsyncClient, who: Person, introduction_id: uuid.UUID
) -> list[tuple[str, str | None]]:
    response = await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(who))
    assert response.status_code == 200, response.text
    return kinds(response.json())


async def test_a_removed_interest_leaves_the_facts_for_both_on_the_next_read(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina = await matchable(api, interests=["food", "music"])
    omar = await matchable(
        api, learns="en", speaks=("ar",), timezone="Africa/Cairo", interests=["food", "music"]
    )
    await wait(api, lina)
    await wait(api, omar)
    introduction_id = await offer(sessions, redis, test_settings, lina, omar)
    for who in (lina, omar):
        assert {("interest", "food"), ("interest", "music")} <= set(
            await facts_seen(api, who, introduction_id)
        )
    changed = await api.put("/v1/me/preferences", json=preferences(["food"]), headers=bearer(lina))
    assert changed.status_code == 200, changed.text
    for who in (lina, omar):
        seen = await facts_seen(api, who, introduction_id)
        assert ("interest", "music") not in seen
        assert ("interest", "food") in seen
        assert seen[0] == ("each_others_language", None)


async def test_partners_keep_their_facts_while_the_room_is_open(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, _ = await partners(api, sessions, redis, test_settings)
    async with sessions() as db:
        introduction_id = await db.scalar(
            select(Room.introduction_id).join(RoomMember).where(RoomMember.user_id == uid(lina))
        )
    assert introduction_id is not None
    for who in (lina, omar):
        assert ("interest", "food") in await facts_seen(api, who, introduction_id)


@pytest.mark.parametrize(
    "ending", ["decline", "expiry", "block", "blocked_by", "end", "leave", "deleted", "restricted"]
)
async def test_facts_are_gone_once_the_relationship_ends(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    ending: str,
) -> None:
    if ending == "expiry":
        long_ago = utcnow() - timedelta(hours=test_settings.introduction_ttl_hours + 1)
        lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings, now=long_ago)
    else:
        lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    if ending in ("end", "leave"):
        await answer(api, lina, introduction_id, "accept")
        room_id = (await answer(api, omar, introduction_id, "accept")).json()["room_id"]
        assert await facts_seen(api, lina, introduction_id) != []
        if ending == "end":
            assert (await api.post("/v1/me/partnership/end", headers=bearer(lina))).status_code == 204
        else:
            left = await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(omar))
            assert left.status_code == 204
    elif ending == "decline":
        assert (await answer(api, omar, introduction_id, "decline")).status_code == 200
    elif ending == "deleted":
        async with sessions() as db:
            await service.on_deletion(db, uid(omar))
            await db.commit()
        assert await facts_seen(api, lina, introduction_id) == []
        return  # Omar is leaving Heloyu: only Lina still reads it
    elif ending == "restricted":  # an accepted partner, then restricted: the room hides them, so do the facts
        await answer(api, lina, introduction_id, "accept")
        await answer(api, omar, introduction_id, "accept")
        assert await facts_seen(api, lina, introduction_id) != []
        async with sessions() as db:
            user = await db.get(User, uid(omar))
            assert user is not None
            await safety.restrict(
                db, user, reason=ReportCategory.HARASSMENT, message=None, ends_at=None, staff_id=None
            )
            await db.commit()
        assert await facts_seen(api, lina, introduction_id) == []
        return
    elif ending in ("block", "blocked_by"):
        blocker, blocked = (lina, omar) if ending == "block" else (omar, lina)
        response = await api.post("/v1/blocks", json={"user_id": str(uid(blocked))}, headers=bearer(blocker))
        assert response.status_code == 204
    for who in (lina, omar):
        assert await facts_seen(api, who, introduction_id) == []


@pytest.mark.parametrize("stage", ["offered", "accepted"])
async def test_a_restricted_person_is_hidden_from_the_introduction_as_in_the_room(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    stage: str,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    assert (await upload(api, omar, jpeg())).status_code == 200
    shown = await api.put("/v1/me/visibility/photo", json={"visibility": "matches"}, headers=bearer(omar))
    assert shown.status_code in (200, 204), shown.text
    if stage == "accepted":
        await answer(api, lina, introduction_id, "accept")
        await answer(api, omar, introduction_id, "accept")
    path = f"/v1/introductions/{introduction_id}/people/{uid(omar)}/photo"
    assert (await api.get(path, headers=bearer(lina))).status_code == 200
    async with sessions() as db:
        user = await db.get(User, uid(omar))
        assert user is not None
        await safety.restrict(
            db, user, reason=ReportCategory.HARASSMENT, message=None, ends_at=None, staff_id=None
        )
        await db.commit()
    view = await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(lina))
    assert view.status_code == 200, view.text
    body = view.json()
    assert body["people"] == []
    assert body["facts"] == []
    assert str(uid(omar)) not in view.text
    assert (await api.get(path, headers=bearer(lina))).status_code == 404


async def test_final_yes_after_helper_lowers_level(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    await answer(api, lina, introduction_id, "accept")
    changed = await api.put(
        "/v1/me/languages",
        json={
            "targets": [{"code": "ar", "level": "b1"}],
            "active": "ar",
            "spoken": ["en"],
            "spoken_levels": {"en": "b2"},
        },
        headers=bearer(lina),
    )
    assert changed.json()["languages"]["spoken_levels"] == {"en": "b2"}
    assert changed.status_code == 200, changed.text
    last = await answer(api, omar, introduction_id, "accept")
    assert last.status_code == 200
    assert last.json()["state"] == "cancelled"
    assert last.json()["room_id"] is None
    async with AsyncSession(engine) as db:
        assert await db.scalar(select(Room).where(Room.introduction_id == introduction_id)) is None
    assert (await state(api, omar))["state"] == "waiting"


@pytest.mark.parametrize("kind", ["partner", "circle"])
async def test_stopping_blocks_both_searches_and_old_notice_cannot_restart(
    api: AsyncClient, kind: str
) -> None:
    me = await matchable(api)
    headers = bearer(me)
    path = "/v1/me/ai-profile/notice"
    stopped = await api.put(
        path, json={"enabled": False, "version": "introductions-3", "delete_answers": True}, headers=headers
    )
    assert stopped.status_code == 200
    assert (await api.get("/v1/me/questions", headers=headers)).json()["answers"] == []
    assert (await api.put(path, json={"enabled": True, "version": "old"}, headers=headers)).status_code == 422
    for action in ("start", "resume"):
        assert (await api.post(f"/v1/me/matching/{kind}/{action}", headers=headers)).status_code == 409


async def test_profile_publication_is_separate_from_private_drafts(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, iid = await introduced(api, sessions, redis, test_settings)
    mine = bearer(lina)
    theirs = bearer(omar)
    path = "/v1/me/profile/page"
    offer = f"/v1/introductions/{iid}"

    async def write(action: str, revision: int = 0, **params: Any) -> dict[str, Any]:
        response = await api.post(path, json={"action": action, "revision": revision, **params}, headers=mine)
        assert response.status_code == 200, response.text
        result: dict[str, Any] = response.json()
        return result

    assert (await write("prepare"))["state"] == "empty"
    first = await answer(api, lina, iid, "accept")
    assert first.status_code == 200
    last = await answer(api, omar, iid, "accept")
    room = "/v1/rooms/" + last.json()["room_id"]
    updated = await api.put(
        "/v1/me/questions/enjoy_talking",
        headers=mine,
        json={"revision": 1, "state": "answered", "text": "I love cooking"},
    )
    assert updated.status_code == 200
    draft = await write("prepare")
    assert draft["state"] == "draft"
    assert draft["translations"]["ar"]["headline"]
    assert draft["published"] == {}
    for url in (offer, room, "/v1/rooms"):
        read = await api.get(url, headers=theirs)
        assert read.status_code == 200
        assert draft["draft"]["headline"] not in read.text
        assert "I love cooking" not in read.text
    assert (
        await api.post(path, headers=theirs, json={"action": "approve", "revision": draft["revision"]})
    ).status_code == 409
    edited = await write("edit", draft["revision"], section="headline", text="I like cooking together")
    assert "I like cooking together" not in (await api.get(room, headers=theirs)).text
    published = await write("approve", edited["revision"])
    assert published["state"] == "approved"
    assert "I like cooking together" in (await api.get(room, headers=theirs)).text
    assert (
        await api.post(path, headers=mine, json={"action": "approve", "revision": draft["revision"]})
    ).status_code == 409
    changed = await write("rewrite", published["revision"], section="headline")
    assert changed["draft"]["headline"] != changed["published"]["headline"]
    view = await api.get(room, headers=theirs)
    assert changed["draft"]["headline"] not in view.text
    assert "I like cooking together" in view.text
    for tier in ("hidden", "close"):
        changed = await write("visibility", changed["revision"], section="headline", tier=tier)
        assert "I like cooking together" not in (await api.get(room, headers=theirs)).text
    changed = await write("remove", changed["revision"], section="headline")
    assert "headline" not in changed["draft"]
    assert "headline" not in changed["published"]
    stop = await api.put(
        "/v1/me/ai-profile/notice", headers=mine, json={"enabled": False, "version": "introductions-3"}
    )
    assert stop.status_code == 200
    assert (await write("prepare"))["state"] == "empty"
    assert (await api.get(room, headers=theirs)).status_code == 200


async def test_open_offer_excludes_unapproved_page_and_block_hides_publication(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, iid = await introduced(api, sessions, redis, test_settings)
    mine = bearer(lina)
    theirs = bearer(omar)
    path = "/v1/me/profile/page"
    offer = f"/v1/introductions/{iid}"

    async def write(action: str, revision: int = 0, **params: Any) -> dict[str, Any]:
        response = await api.post(path, json={"action": action, "revision": revision, **params}, headers=mine)
        assert response.status_code == 200, response.text
        result: dict[str, Any] = response.json()
        return result

    assert (
        await api.put(
            "/v1/me/questions/enjoy_talking",
            headers=mine,
            json={"revision": 1, "state": "answered", "text": "I love films"},
        )
    ).status_code == 200
    draft = await write("prepare")
    assert draft["draft"]["headline"]
    view = await api.get(offer, headers=theirs)
    assert view.json()["people"][0]["approved_page"] == {}
    assert draft["draft"]["headline"] not in view.text
    changed = await write("edit", draft["revision"], section="headline", text="I like watching films")
    published = await write("approve", changed["revision"])
    assert "I like watching films" in (await api.get(offer, headers=theirs)).text
    assert (
        await api.put(
            "/v1/me/questions/about_you",
            headers=mine,
            json={"revision": 1, "state": "answered", "text": "I like cooking"},
        )
    ).status_code == 200
    new = await write("prepare")
    assert new["published"] == published["published"]
    assert new["draft"]["headline"] == "I like watching films"
    assert (await api.post("/v1/blocks", json={"user_id": str(uid(omar))}, headers=mine)).status_code == 204
    assert "I like watching films" not in (await api.get(offer, headers=theirs)).text


@pytest.mark.parametrize("stage", ["offer", "final"])
async def test_old_notice_excludes_both_sides_of_partner_offer(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    stage: str,
) -> None:
    from sqlalchemy import update

    from heloyu.modules.accounts.models import ConsentRecord

    a, b = await pair(api)
    await wait(api, a)
    await wait(api, b)
    iid = await offer(sessions, redis, test_settings, a, b) if stage == "final" else None
    if iid:
        await answer(api, a, iid, "accept")
    async with sessions() as db:
        await db.execute(
            update(ConsentRecord)
            .where(ConsentRecord.user_id == uid(a), ConsentRecord.kind == "ai_profile")
            .values(document_version="old")
        )
        await db.commit()
        assert await matching_service.recheck(db, uid(b), uid(a), "partner") == "not_ready"
        if iid is None:
            assert await service.offer(db, redis, test_settings, uid(a), uid(b)) is None
    if iid:
        response = await answer(api, b, iid, "accept")
        assert response.json()["state"] == "cancelled"
        assert response.json()["room_id"] is None


async def test_edit_during_partner_offer(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    a, b, iid = await introduced(api, sessions, redis, test_settings)
    assert (await answer(api, a, iid, "accept")).status_code == 200
    updated = await api.put(
        "/v1/me/questions/about_you",
        headers=bearer(b),
        json={"revision": 1, "state": "answered", "text": "I enjoy music"},
    )
    assert updated.status_code == 200
    assert (await answer(api, b, iid, "accept")).json()["room_id"]


async def test_partner_sweep_reaches_a_pair_behind_two_hundred_unsuitable_requests(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    from heloyu.modules.accounts.models import User

    first = await matchable(api)
    second = await matchable(api, learns="en", speaks=("ar",))
    await wait(api, first)
    await wait(api, second)
    await only_these_wait(sessions, first, second)
    async with sessions() as db:
        language = await db.scalar(select(MatchRequest.language_id).where(MatchRequest.user_id == uid(first)))
        seekers = [User(auth_subject=uuid.uuid4(), status="pending_eligibility") for _ in range(200)]
        db.add_all(seekers)
        await db.flush()
        db.add_all(
            [
                MatchRequest(
                    user_id=u.id,
                    format="partner",
                    language_id=language,
                    waiting_since=utcnow() - timedelta(days=1),
                )
                for u in seekers
            ]
        )
        await db.commit()
    assert await service.run(sessions, redis, test_settings) == 0
    assert await service.run(sessions, redis, test_settings) == 1
    assert (await state(api, first))["introduction"]["id"] == (await state(api, second))["introduction"]["id"]


async def test_students_partner_membership_expires_between_acceptances(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    from heloyu.modules.universities.models import UniversityMembership
    from tests.integration.test_campus import join, make_university

    a, b = await pair(api)
    for who in (a, b):
        campus = await make_university(sessions)
        await join(api, who, f"u{uuid.uuid4().hex[:8]}@{campus.domain}")
    assert (
        await api.patch("/v1/me/settings", json={"scope": "students"}, headers=bearer(a))
    ).status_code == 200
    await wait(api, a)
    await wait(api, b)
    iid = await offer(sessions, redis, test_settings, a, b)
    assert (await answer(api, a, iid, "accept")).status_code == 200
    async with sessions() as db:
        past = utcnow() - timedelta(days=1)
        await db.execute(
            update(UniversityMembership)
            .where(UniversityMembership.user_id == uid(b))
            .values(verified_at=past - timedelta(days=365), expires_at=past)
        )
        await db.commit()
    last = await answer(api, b, iid, "accept")
    assert last.json()["state"] == "cancelled"
    assert last.json()["room_id"] is None
    assert (await api.get("/v1/me/settings", headers=bearer(a))).json()["scope"] == "students"


async def test_world_and_country_introduction_keeps_declared_country_private(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    world = await matchable(api, scope="world", home_country="IE")
    local = await matchable(api, learns="en", speaks=("ar",), scope="country", home_country="IE")
    different = await matchable(api, scope="world", home_country="EG")
    assert (await api.get("/v1/me/settings", headers=bearer(different))).json()["home_country"] == "EG"
    for person in (local, different, world):
        await wait(api, person)
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(different), uid(local)) is None
    iid = await offer(sessions, redis, test_settings, world, local)
    for person in (world, local):
        view = await api.get(f"/v1/introductions/{iid}", headers=bearer(person))
        assert view.status_code == 200
        assert "home_country" not in view.text
        assert '"IE"' not in view.text
        last = await answer(api, person, iid, "accept")
    assert last.json()["state"] == "accepted"
    for person in (world, local):
        room = await api.get(
            "/v1/rooms/" + last.json()["room_id"], params={"locale": "en"}, headers=bearer(person)
        )
        assert room.status_code == 200
        assert "home_country" not in room.text
        assert '"IE"' not in room.text
