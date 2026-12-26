"""Circles against the real test database and Redis (4.5; MAT-03, MAT-15, CIR-02, CIR-04, CIR-05).

Acceptance (docs/phase-4-status.md, 4.5): three people who all fit each other are offered a circle;
while it forms, each sees how many said yes but never who; when all three say yes the room opens for up
to five; free seats are offered one at a time to someone who fits every member; two people taking the
last seat at once leave exactly one in it; a "Not now" keeps nobody apart; the person who blocks inside a
circle leaves it and is first in line for another, and the others only see that someone left.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu.core.config import Settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.introductions import circles, service
from heloyu.modules.introductions.models import Introduction, PairExclusion
from heloyu.modules.introductions.models import IntroductionParticipant as Participant
from heloyu.modules.rooms.models import Room, RoomMember
from tests.integration.test_introductions import only_these_wait, state
from tests.integration.test_matching import matchable, uid
from tests.support.accounts import bearer

pytestmark = [
    pytest.mark.usefixtures("retire_new_people"),
    pytest.mark.integration,
    pytest.mark.covers("introductions", "matching", "safety"),
]

Person = dict[str, Any]


@pytest.fixture(autouse=True)
def backup_window(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise existing same-language flows with an immediate configured backup."""
    monkeypatch.setattr(test_settings, "circle_backup_days", 0)


@pytest.fixture
async def redis(test_settings: Settings) -> AsyncIterator[Redis]:
    client = Redis.from_url(str(test_settings.redis_url))
    yield client
    await client.aclose()


@pytest.fixture
def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture(autouse=True)
async def no_other_open_circles(engine: AsyncEngine) -> None:
    """Free seats in another test's circle would be offered to this test's people first (as they should
    be), so each test starts with none open in this isolated, per-worker test database."""
    async with AsyncSession(engine) as db:
        await db.execute(
            update(Room).where(Room.kind == "circle", Room.closed_at.is_(None)).values(closed_at=utcnow())
        )
        await db.commit()


async def learners(api: AsyncClient, count: int, **preferences: Any) -> list[Person]:
    """People learning Arabic who asked for a circle."""
    people = []
    for _ in range(count):
        who = await matchable(api, learns="ar", speaks=("en",), **preferences)
        started = await api.post("/v1/me/matching/circle/start", headers=bearer(who))
        assert started.status_code == 200, started.text
        people.append(who)
    return people


async def circle_of(engine: AsyncEngine, who: Person) -> uuid.UUID | None:
    async with AsyncSession(engine) as db:
        return await db.scalar(
            select(Participant.introduction_id)
            .join(Introduction, Introduction.id == Participant.introduction_id)
            .where(Participant.user_id == uid(who), Introduction.format == "circle", Participant.open)
        )


async def say(api: AsyncClient, who: Person, introduction_id: uuid.UUID, verb: str = "accept") -> Any:
    return await api.post(f"/v1/introductions/{introduction_id}/{verb}", headers=bearer(who))


async def opened(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
) -> tuple[list[Person], uuid.UUID]:
    people = await learners(api, 3)
    await only_these_wait(sessions, *people)
    assert await circles.run(sessions, redis, settings) == 1
    introduction_id = await circle_of(engine, people[0])
    assert introduction_id is not None
    for who in people:
        assert (await say(api, who, introduction_id)).status_code == 200
    room_id = (await state(api, people[0], "circle"))["room"]["id"]
    return people, uuid.UUID(room_id)


async def members(engine: AsyncEngine, room_id: uuid.UUID) -> set[uuid.UUID]:
    async with AsyncSession(engine) as db:
        return set(
            await db.scalars(
                select(RoomMember.user_id).where(RoomMember.room_id == room_id, RoomMember.left_at.is_(None))
            )
        )


# --- forming ------------------------------------------------------------------------------------------------
async def test_three_who_fit_are_offered_a_circle_and_see_counts_never_names(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people = await learners(api, 3)
    await only_these_wait(sessions, *people)
    assert await circles.run(sessions, redis, test_settings) == 1
    introduction_id = await circle_of(engine, people[0])
    assert introduction_id is not None
    assert {await circle_of(engine, who) for who in people} == {introduction_id}
    first = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(people[0]))).json()
    assert (first["format"], first["size"], first["said_yes"], first["seat"]) == ("circle", 3, 0, False)
    assert first["people"] == []  # nobody is named until the circle opens
    assert first["facts"] == [{"kind": "same_language", "value": None}]
    await say(api, people[0], introduction_id)
    await say(api, people[1], introduction_id)
    third = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(people[2]))).json()
    assert third["said_yes"] == 2
    assert third["people"] == []
    photo = f"/v1/introductions/{introduction_id}/people/{uid(people[0])}/photo"
    assert (await api.get(photo, headers=bearer(people[2]))).status_code == 404
    done = (await say(api, people[2], introduction_id)).json()
    assert done["state"] == "accepted"
    assert done["room_id"] is not None
    assert len(done["people"]) == 2  # now they share a room: shown as each allows
    async with AsyncSession(engine) as db:
        room = await db.get(Room, uuid.UUID(done["room_id"]))
        assert room is not None
        assert (room.kind, room.capacity) == ("circle", 5)
    for who in people:
        now = await state(api, who, "circle")
        assert now["state"] == "matched"
        assert now["room"]["id"] == done["room_id"]


async def test_every_pair_must_fit_so_one_mismatch_keeps_those_two_apart(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    others = await learners(api, 2)
    far = await learners(api, 1, level="c2")  # b1 and c2 are three steps apart
    await only_these_wait(sessions, *others, *far)
    assert await circles.run(sessions, redis, test_settings) == 0
    assert await circle_of(engine, others[0]) is None
    fitting = await learners(api, 1, level="b2")
    await only_these_wait(sessions, *others, *far, *fitting)
    assert await circles.run(sessions, redis, test_settings) == 1
    assert await circle_of(engine, far[0]) is None
    assert await circle_of(engine, fitting[0]) is not None


async def test_a_not_now_ends_the_offer_for_all_keeps_their_places_and_nobody_apart(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people = await learners(api, 3)
    await only_these_wait(sessions, *people)
    await circles.run(sessions, redis, test_settings)
    introduction_id = await circle_of(engine, people[0])
    assert introduction_id is not None
    await say(api, people[0], introduction_id)
    declined = await say(api, people[1], introduction_id, "decline")
    assert declined.json()["state"] == "declined"
    for who in people:
        assert (await state(api, who, "circle"))["state"] == "waiting"
    async with AsyncSession(engine) as db:
        kept_apart = await db.scalar(
            select(func.count())
            .select_from(PairExclusion)
            .where(PairExclusion.user_low.in_([uid(who) for who in people]))
        )
    assert kept_apart == 0
    now = utcnow()
    ids = [uid(person) for person in people]
    async with sessions() as db:
        assert await circles.backup_candidates(db, ids, test_settings, now) == {ids[0], ids[2]}
        later = now + timedelta(hours=25)
        assert await circles.backup_candidates(db, ids, test_settings, later) == set(ids)
        assert await circles.offer_new(db, redis, test_settings, ids, later) is None
    other = await matchable(api, learns="en", speaks=("ar",))
    await api.post("/v1/me/matching/circle/start", headers=bearer(other))
    async with sessions() as db:
        assert await circles.offer_new(db, redis, test_settings, [*ids[:2], uid(other)]) is not None


async def test_the_final_yes_rechecks_every_pair(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people = await learners(api, 3)
    await only_these_wait(sessions, *people)
    await circles.run(sessions, redis, test_settings)
    introduction_id = await circle_of(engine, people[0])
    assert introduction_id is not None
    await say(api, people[0], introduction_id)
    await say(api, people[1], introduction_id)
    blocked = await api.post("/v1/blocks", json={"user_id": str(uid(people[0]))}, headers=bearer(people[1]))
    assert blocked.status_code == 204  # the block itself cancels the forming circle
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, introduction_id)
        assert row is not None
        assert row.state == "cancelled"
    people2 = await learners(api, 3)
    await only_these_wait(sessions, *people2)
    await circles.run(sessions, redis, test_settings)
    second = await circle_of(engine, people2[0])
    assert second is not None
    await say(api, people2[0], second)
    await say(api, people2[1], second)
    paused = await api.patch("/v1/me/settings", json={"matching_paused": True}, headers=bearer(people2[0]))
    assert paused.status_code == 200  # "Friends stay": someone pauses before the last yes
    last = (await say(api, people2[2], second)).json()
    assert last["state"] == "cancelled"
    assert last["room_id"] is None


# --- seats -----------------------------------------------------------------------------------------------
async def test_free_seats_are_offered_one_at_a_time_to_someone_who_fits_everyone(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, room_id = await opened(api, engine, sessions, redis, test_settings)
    newcomers = await learners(api, 2)
    await only_these_wait(sessions, *newcomers)
    assert await circles.run(sessions, redis, test_settings) == 1  # one seat offered, not two
    invited = [who for who in newcomers if await circle_of(engine, who)]
    assert len(invited) == 1
    seat_id = await circle_of(engine, invited[0])
    assert seat_id is not None
    view = (await api.get(f"/v1/introductions/{seat_id}", headers=bearer(invited[0]))).json()
    assert (view["seat"], view["circle_members"], view["size"], view["said_yes"]) == (True, 3, 1, None)
    assert view["people"] == []
    assert await circles.run(sessions, redis, test_settings) == 0  # still one invitation at a time
    joined = (await say(api, invited[0], seat_id)).json()
    assert joined["state"] == "accepted"
    assert joined["room_id"] == str(room_id)
    assert await members(engine, room_id) == {uid(who) for who in (*people, invited[0])}
    assert await circles.run(sessions, redis, test_settings) == 1  # the next seat


async def test_two_people_taking_the_last_seat_at_once_leave_exactly_one_in_it(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    _, room_id = await opened(api, engine, sessions, redis, test_settings)
    fourth = await learners(api, 1)
    async with sessions() as db:
        seat = await circles.invite(db, redis, test_settings, room_id, uid(fourth[0]))
        assert seat is not None
        await db.commit()
    await say(api, fourth[0], seat.id)
    racers = await learners(api, 2)
    seats = []
    for who in racers:  # two invitations to the one free seat
        async with sessions() as db:
            made = await circles.invite(db, redis, test_settings, room_id, uid(who))
            assert made is not None
            await db.commit()
            seats.append(made.id)

    async def take(who: Person, seat_id: uuid.UUID) -> None:
        async with sessions() as db:
            await service.respond(db, redis, test_settings, uid(who), seat_id, True)
            await db.commit()

    await asyncio.gather(*(take(who, seat_id) for who, seat_id in zip(racers, seats, strict=True)))
    assert len(await members(engine, room_id)) == 5
    async with AsyncSession(engine) as db:
        outcomes = sorted(
            [(await db.get(Introduction, seat_id)).state for seat_id in seats]  # type: ignore[union-attr]
        )
    assert outcomes == ["accepted", "cancelled"]
    async with sessions() as db:  # full: nobody else is invited
        assert await circles.invite(db, redis, test_settings, room_id, uuid.uuid4()) is None


async def test_someone_who_declined_a_seat_isnt_offered_that_circle_again_during_the_cooldown(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    _, room_id = await opened(api, engine, sessions, redis, test_settings)
    newcomer = await learners(api, 1)
    async with sessions() as db:
        seat = await circles.invite(db, redis, test_settings, room_id, uid(newcomer[0]))
        assert seat is not None
        await db.commit()
    await say(api, newcomer[0], seat.id, "decline")
    async with sessions() as db:
        assert await circles.invite(db, redis, test_settings, room_id, uid(newcomer[0])) is None


async def test_a_seat_is_refused_to_anyone_who_doesnt_fit_or_isnt_waiting(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, room_id = await opened(api, engine, sessions, redis, test_settings)
    far = await learners(api, 1, level="c2")
    english = await matchable(api, learns="en", speaks=("ar",))
    await api.post("/v1/me/matching/circle/start", headers=bearer(english))
    idle = await matchable(api)
    async with sessions() as db:
        assert await circles.invite(db, redis, test_settings, room_id, uid(far[0])) is None  # level
        assert await circles.invite(db, redis, test_settings, room_id, uid(english)) is None  # language
        assert await circles.invite(db, redis, test_settings, room_id, uid(idle)) is None  # not waiting
        assert await circles.invite(db, redis, test_settings, uuid.uuid4(), uid(far[0])) is None  # no room
        assert await circles.offer_new(db, redis, test_settings, [uid(people[0])]) is None  # too few


async def test_a_seat_in_a_circle_that_closed_meanwhile_is_cancelled(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    _, room_id = await opened(api, engine, sessions, redis, test_settings)
    newcomer = await learners(api, 1)
    async with sessions() as db:
        seat = await circles.invite(db, redis, test_settings, room_id, uid(newcomer[0]))
        assert seat is not None
        await db.commit()
    async with sessions() as db:
        await service.close_room(db, room_id, "removed", utcnow())
        await db.commit()
    late = (await say(api, newcomer[0], seat.id)).json()
    assert late["state"] == "cancelled"
    assert (await state(api, newcomer[0], "circle"))["state"] == "waiting"


async def test_a_seat_is_cancelled_when_the_newcomer_no_longer_fits_at_the_yes(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, room_id = await opened(api, engine, sessions, redis, test_settings)
    newcomer = await learners(api, 1)
    async with sessions() as db:
        seat = await circles.invite(db, redis, test_settings, room_id, uid(newcomer[0]))
        assert seat is not None
        await db.commit()
    async with sessions() as db:
        await service.exclude(db, uid(newcomer[0]), uid(people[0]), "blocked", None)
        await db.commit()
    late = (await say(api, newcomer[0], seat.id)).json()
    assert late["state"] == "cancelled"


# --- blocks inside a circle ------------------------------------------------------------------------------
async def test_whoever_blocks_inside_a_circle_leaves_it_first_in_line_and_the_circle_stays(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, room_id = await opened(api, engine, sessions, redis, test_settings)
    blocker, blocked = people[0], people[1]
    assert (await api.post("/v1/me/matching/circle/start", headers=bearer(blocker))).status_code == 200
    async with sessions() as db:
        original = await db.get(Room, room_id)
        assert original
        second = Room(
            kind="circle", language_id=original.language_id, capacity=3, circle_kind="same_language"
        )
        db.add(second)
        await db.flush()
        for who in (blocker, blocked):
            db.add(RoomMember(room_id=second.id, user_id=uid(who), kind="circle"))
        await db.commit()
    response = await api.post("/v1/blocks", json={"user_id": str(uid(blocked))}, headers=bearer(blocker))
    assert response.status_code == 204
    assert await members(engine, second.id) == {uid(blocked)}
    assert await members(engine, room_id) == {uid(people[1]), uid(people[2])}
    async with AsyncSession(engine) as db:
        room = await db.get(Room, room_id)
        assert room is not None
        assert room.closed_at is None  # below three it stays open and refills
        left = await db.get(RoomMember, (room_id, uid(blocker)))
        assert left is not None
        assert left.left_reason == "left"  # the others see only that someone left
    now = await state(api, blocker, "circle")
    assert now["state"] == "waiting"
    assert datetime.fromisoformat(now["waiting_since"]) < utcnow() - timedelta(days=13)  # first in line
    assert (await state(api, blocked, "circle"))["state"] == "matched"


async def test_a_block_cancels_a_seat_invitation_to_the_blocked_persons_circle(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, room_id = await opened(api, engine, sessions, redis, test_settings)
    newcomer = await learners(api, 1)
    async with sessions() as db:
        seat = await circles.invite(db, redis, test_settings, room_id, uid(newcomer[0]))
        assert seat is not None
        await db.commit()
    await api.post("/v1/blocks", json={"user_id": str(uid(newcomer[0]))}, headers=bearer(people[2]))
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, seat.id)
        assert row is not None
        assert row.state == "cancelled"
    assert await members(engine, room_id) == {uid(who) for who in people}  # the member who blocked stays


async def test_a_circle_pass_does_nothing_when_matching_is_off_or_nobody_waits(
    sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    off = test_settings.model_copy(update={"matching_enabled": False})
    assert await circles.run(sessions, redis, off) == 0
    await only_these_wait(sessions)
    assert await circles.run(sessions, redis, test_settings) == 0


# --- the edges: every denial path (AGENTS.md rule 15) -------------------------------------------------------
async def drop_preferences(engine: AsyncEngine, who: Person) -> None:
    """Someone whose setup is no longer complete (their preferences row is gone)."""
    from sqlalchemy import delete

    from heloyu.modules.profiles.models import Preferences

    async with AsyncSession(engine) as db:
        await db.execute(delete(Preferences).where(Preferences.user_id == uid(who)))
        await db.commit()


async def test_an_offer_needs_everyone_still_ready_and_the_database_backs_one_open_circle(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    people = await learners(api, 3)
    await drop_preferences(engine, people[2])
    async with sessions() as db:
        assert await circles.offer_new(db, redis, test_settings, [uid(who) for who in people]) is None
    others = await learners(api, 3)
    async with sessions() as db:
        first = await circles.offer_new(db, redis, test_settings, [uid(who) for who in others])
        assert first is not None
        await db.commit()
    more = await learners(api, 2)
    monkeypatch.setattr(circles, "why_not_together", lambda _people: None)  # the index still holds
    async with sessions() as db:
        ids = [uid(others[0]), *(uid(who) for who in more)]
        assert await circles.offer_new(db, redis, test_settings, ids) is None


async def test_passes_skip_people_whose_setup_is_incomplete_and_seats_nobody_fits(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, room_id = await opened(api, engine, sessions, redis, test_settings)
    far = await learners(api, 1, level="c2")
    broken = await learners(api, 1)
    await drop_preferences(engine, broken[0])
    await only_these_wait(sessions, *far, *broken)
    assert await circles.run(sessions, redis, test_settings) == 0
    async with sessions() as db:
        assert await circles.invite(db, redis, test_settings, room_id, uid(broken[0])) is None
    assert await members(engine, room_id) == {uid(who) for who in people}


async def test_a_circle_with_nobody_left_in_it_offers_no_seat(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    _, room_id = await opened(api, engine, sessions, redis, test_settings)
    async with AsyncSession(engine) as db:
        await db.execute(
            update(RoomMember)
            .where(RoomMember.room_id == room_id)
            .values(left_at=utcnow(), left_reason="left")
        )
        await db.commit()
    newcomer = await learners(api, 1)
    async with sessions() as db:
        assert await circles.invite(db, redis, test_settings, room_id, uid(newcomer[0])) is None


async def test_blocking_someone_outside_the_circle_leaves_a_seat_invitation_alone(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    _, room_id = await opened(api, engine, sessions, redis, test_settings)
    newcomer = await learners(api, 1)
    stranger = await matchable(api)
    async with sessions() as db:
        seat = await circles.invite(db, redis, test_settings, room_id, uid(newcomer[0]))
        assert seat is not None
        await db.commit()
    await api.post("/v1/blocks", json={"user_id": str(uid(stranger))}, headers=bearer(newcomer[0]))
    async with AsyncSession(engine) as db:
        row = await db.get(Introduction, seat.id)
        assert row is not None
        assert row.state == "offered"


# --- CIR-09: facts never outlive membership ---------------------------------------------------------------
async def test_circle_facts_show_only_while_the_viewer_is_still_in_the_circle(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, room_id = await opened(api, engine, sessions, redis, test_settings)
    async with AsyncSession(engine) as db:
        introduction_id = await db.scalar(select(Room.introduction_id).where(Room.id == room_id))
    assert introduction_id is not None

    async def facts(who: Person) -> Any:
        response = await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(who))
        assert response.status_code == 200, response.text
        return response.json()["facts"]

    assert await facts(people[0]) == [{"kind": "same_language", "value": None}]
    assert (await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(people[0]))).status_code == 204
    assert await facts(people[0]) == []
    assert await facts(people[1]) == [{"kind": "same_language", "value": None}]


async def test_a_declined_circle_shows_no_facts(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people = await learners(api, 3)
    await only_these_wait(sessions, *people)
    assert await circles.run(sessions, redis, test_settings) == 1
    introduction_id = await circle_of(engine, people[0])
    assert introduction_id is not None
    assert (await say(api, people[0], introduction_id, "decline")).status_code == 200
    for who in people:
        body = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(who))).json()
        if body["state"] != "offered":
            assert body["facts"] == []
    declined = (await api.get(f"/v1/introductions/{introduction_id}", headers=bearer(people[0]))).json()
    assert declined["facts"] == []


@pytest.mark.parametrize("stage", ["offer", "final"])
async def test_an_expired_notice_stops_a_circle(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    stage: str,
) -> None:
    from heloyu.modules.accounts.models import ConsentRecord

    people = await learners(api, 3)
    ids = [uid(p) for p in people]
    iid = None
    async with sessions() as db:
        if stage == "final":
            offered = await circles.offer_new(db, redis, test_settings, ids)
            assert offered is not None
            iid = offered.id
            await db.commit()
            for person in people[:2]:
                assert (await say(api, person, iid)).status_code == 200
        await db.execute(
            update(ConsentRecord)
            .where(ConsentRecord.user_id == ids[0], ConsentRecord.kind == "ai_profile")
            .values(document_version="old")
        )
        await db.commit()
        if iid is None:
            assert await circles.offer_new(db, redis, test_settings, ids) is None
    if iid:
        result = (await say(api, people[2], iid)).json()
        assert result["state"] == "cancelled"
        assert result["room_id"] is None


async def test_edit_during_circle_offer(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people = await learners(api, 3)
    await only_these_wait(sessions, *people)
    assert await circles.run(sessions, redis, test_settings) == 1
    iid = await circle_of(engine, people[0])
    assert iid
    for who in people[:2]:
        await say(api, who, iid)
    updated = await api.put(
        "/v1/me/questions/about_you",
        headers=bearer(people[2]),
        json={"revision": 1, "state": "answered", "text": "I enjoy music"},
    )
    assert updated.status_code == 200
    assert (await say(api, people[2], iid)).json()["room_id"]


async def test_exchange_opens_with_two_languages_and_no_names_before_acceptance(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people = await learners(api, 2)
    other = await matchable(api, learns="en", speaks=("ar",), level="c2")
    assert (await api.post("/v1/me/matching/circle/start", headers=bearer(other))).status_code == 200
    people.append(other)
    await only_these_wait(sessions, *people)
    assert await circles.run(sessions, redis, test_settings) == 1
    iid = await circle_of(engine, other)
    assert iid
    for person in people:
        offer = (await api.get(f"/v1/introductions/{iid}", headers=bearer(person))).json()
        assert offer["circle_kind"] == "exchange"
        assert set(offer["circle_languages"]) == {"ar", "en"}
        assert offer["people"] == []
        assert "score" not in offer
        result = await say(api, person, iid)
        assert result.status_code == 200
    room_id = result.json()["room_id"]
    room = (await api.get(f"/v1/rooms/{room_id}", headers=bearer(other))).json()
    assert room["circle_kind"] == "exchange"
    assert {room["language"]["code"], room["second_language"]["code"]} == {"ar", "en"}
    assert set(room["opening_translations"]) == {"en", "ar"}
    assert room["context"]["circle_kind"] == "exchange"
    assert room["context"]["second_language_code"] == room["second_language"]["code"]
    assert "helper" not in str(room)
    assert (await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(other))).status_code == 204
    after = (await api.get(f"/v1/rooms/{room_id}", headers=bearer(people[0]))).json()
    assert after["missing_language"] == "ar"
    assert str(uid(other)) not in str(after)
    same = (await learners(api, 1))[0]
    replacement = await matchable(api, learns="en", speaks=("ar",))
    assert (await api.post("/v1/me/matching/circle/start", headers=bearer(replacement))).status_code == 200
    await only_these_wait(sessions, same, replacement)
    assert await circles.run(sessions, redis, test_settings) == 1
    assert await circle_of(engine, same) is None
    seat = await circle_of(engine, replacement)
    assert seat
    assert (await say(api, replacement, seat)).json()["room_id"] == room_id
    assert "score" not in str(room)


async def test_backup_wait_and_preference_preserve_queue_position(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people = await learners(api, 3)
    await only_these_wait(sessions, *people)
    test_settings.circle_backup_days = 7
    now = utcnow()
    assert await circles.run(sessions, redis, test_settings, now + timedelta(days=6)) == 0
    assert await circles.run(sessions, redis, test_settings, now + timedelta(days=7)) == 1
    me = people[0]
    iid = await circle_of(engine, me)
    assert iid
    before = await state(api, me, "circle")
    response = await api.post(f"/v1/introductions/{iid}/keep-waiting", headers=bearer(me))
    assert response.status_code == 200
    after = await state(api, me, "circle")
    assert after["exchange_only"] is True
    assert after["waiting_since"] == before["waiting_since"]
    assert await circles.run(sessions, redis, test_settings, now + timedelta(days=10)) == 0
    assert (await api.post("/v1/me/matching/circle/allow-backup", headers=bearer(me))).status_code == 200
    assert await circles.run(sessions, redis, test_settings, now + timedelta(days=10)) == 0
    assert await circles.run(sessions, redis, test_settings, now + timedelta(days=100)) == 1


async def test_immediate_backup_for_waitlisted_spoken_language(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    test_settings.circle_backup_days = 7
    people = [await matchable(api, speaks=("es",)) for _ in range(3)]
    for person in people:
        assert (await api.post("/v1/me/matching/circle/start", headers=bearer(person))).status_code == 200
    await only_these_wait(sessions, *people)
    assert await circles.run(sessions, redis, test_settings) == 1
    iid = await circle_of(engine, people[0])
    offer = (await api.get(f"/v1/introductions/{iid}", headers=bearer(people[0]))).json()
    assert offer["immediate_backup"]
    assert offer["circle_kind"] == "same_language"
    assert offer["people"] == []


async def test_second_circle_exchange_and_third_refused(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, first = await opened(api, engine, sessions, redis, test_settings)
    me = people[0]
    start = await api.post("/v1/me/matching/circle/start", headers=bearer(me))
    assert start.json()["circle_limit"] == 2
    assert (await state(api, me, "circle"))["state"] == "waiting"
    others = await learners(api, 2)
    async with sessions() as db:
        assert await circles.offer_new(db, redis, test_settings, [uid(p) for p in (me, *others)]) is None
    other = await matchable(api, learns="en", speaks=("ar",))
    await api.post("/v1/me/matching/circle/start", headers=bearer(other))
    selected = [me, others[0], other]
    async with sessions() as db:
        offered = await circles.offer_new(db, redis, test_settings, [uid(p) for p in selected])
        assert offered
        await db.commit()
    assert (await state(api, me, "circle"))["at_cap"]
    for who in selected:
        assert (await say(api, who, offered.id)).status_code == 200
    assert len((await state(api, me, "circle"))["rooms"]) == 2
    assert uid(me) in await members(engine, first)
    refused = await api.post("/v1/me/matching/circle/start", headers=bearer(me))
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "circles_full"


async def test_exchange_behind_two_hundred_waiters_precedes_immediate_backup(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    from heloyu.modules.accounts.models import User
    from heloyu.modules.introductions.models import MatchRequest

    group = await learners(api, 3)
    first = group[0]
    other = await matchable(api, learns="en", speaks=("ar",))
    await api.post("/v1/me/matching/circle/start", headers=bearer(other))
    await only_these_wait(sessions, *group, other)
    async with sessions() as db:
        language = await db.scalar(select(MatchRequest.language_id).where(MatchRequest.user_id == uid(first)))
        seekers = [User(auth_subject=uuid.uuid4(), status="pending_eligibility") for _ in range(200)]
        db.add_all(seekers)
        await db.flush()
        db.add_all(
            [
                MatchRequest(
                    user_id=u.id,
                    format="circle",
                    language_id=language,
                    waiting_since=utcnow() - timedelta(days=1),
                )
                for u in seekers
            ]
        )
        await db.commit()

    assert await circles.run(sessions, redis, test_settings) == 0
    assert await circles.run(sessions, redis, test_settings) == 1
    assert (await state(api, other, "circle"))["introduction"] is not None


async def test_students_scope_rechecked_for_partner_group_and_seat(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    from heloyu.modules.universities.models import University, UniversityStatus
    from tests.integration.test_campus import join, make_university
    from tests.integration.test_introductions import wait

    a, b = await learners(api, 2)
    c = await matchable(api, learns="en", speaks=("ar",))
    await wait(api, c, "circle")
    uni = await make_university(sessions)
    elsewhere = await make_university(sessions, name="Other University")
    for person in (a, b):
        await join(api, person, f"a{uuid.uuid4().hex[:8]}@{uni.domain}")
    assert (
        await api.patch("/v1/me/settings", json={"scope": "students"}, headers=bearer(a))
    ).status_code == 200
    await wait(api, a)
    await wait(api, c)
    ids = [uid(p) for p in (a, b, c)]
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(a), uid(c)) is None
        assert await circles.offer_new(db, redis, test_settings, ids) is None
        req = await service.open_request(db, uid(a), "circle")
        assert req
        room = Room(kind="circle", capacity=4, language_id=req.language_id)
        db.add(room)
        await db.flush()
        db.add(RoomMember(room_id=room.id, user_id=uid(a), kind="circle"))
        await db.flush()
        assert await circles.invite(db, redis, test_settings, room.id, uid(c)) is None
    await join(api, c, f"c{uuid.uuid4().hex[:8]}@{elsewhere.domain}")
    async with sessions() as db:
        group = await circles.offer_new(db, redis, test_settings, ids)
        assert group
        await db.commit()
    for person in (a, b):
        assert (await say(api, person, group.id)).status_code == 200
    async with sessions() as db:
        await db.execute(
            update(University).where(University.id == elsewhere.id).values(status=UniversityStatus.PAUSED)
        )
        await db.commit()
    await say(api, c, group.id)
    async with sessions() as db:
        closed = await db.get(Introduction, group.id)
        assert closed is not None
        assert closed.state == "cancelled"
