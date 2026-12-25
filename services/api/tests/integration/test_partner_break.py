"""The partner break against the real test database and Redis (CIR-10, requirements v1.2).

Acceptance (docs/phase-4-status.md, "4.6 v1.2: partner break"): each person starts and ends only their own
break, idempotently, in a partner room only; outsiders and former members get 404 and a restricted account
403. While either is on a break the partnership counts toward neither person's limit, so each may be
introduced and matched, only after asking. A new partner needs fewer active partnerships than the limit (1)
and fewer partnerships in total than the cap (5), counted again under locks at the offer and the final yes.
Ending a break always works and nobody loses a partnership; someone back at the limit has their waiting
request closed while an open introduction stays valid. Activity is recomputed for everyone affected
on every change. With several partnerships, ending or leaving one closes only that room. Block, deletion
and restriction work as before and clear the break; pause, mute and Close are untouched. Nothing tells one
partner about the other's other partners.

People: Sara learns Arabic and speaks English. Her partners (Omar, Maya, ...) learn English and speak
Arabic, so they fit Sara and never each other. Lina is a second partner for Omar.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu.core.config import Settings
from heloyu.core.errors import AppError
from heloyu.modules.accounts.models import User
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.introductions import service
from heloyu.modules.introductions.models import Introduction, MatchRequest
from heloyu.modules.profiles.models import UserSettings
from heloyu.modules.rooms import breaks
from heloyu.modules.rooms.models import CloseGrant, Room, RoomMember
from heloyu.modules.safety import service as safety
from heloyu.modules.safety.models import ReportCategory
from tests.integration.test_introductions import answer, offer, only_these_wait, request_of, state, wait
from tests.integration.test_matching import matchable, uid
from tests.integration.test_rooms import circle_room
from tests.support.accounts import bearer

pytestmark = [
    pytest.mark.usefixtures("retire_new_people"),
    pytest.mark.integration,
    pytest.mark.covers("introductions", "matching", "safety", "privacy", "profiles"),
]

Person = dict[str, Any]


@pytest.fixture(autouse=True)
def original_limits(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(test_settings, "partner_limit", 1)


@pytest.fixture
async def redis(test_settings: Settings) -> AsyncIterator[Redis]:
    client = Redis.from_url(str(test_settings.redis_url))
    yield client
    await client.aclose()


@pytest.fixture
def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def sara_like(api: AsyncClient) -> Person:
    return await matchable(api)  # learns Arabic, speaks English


async def her_kind(api: AsyncClient) -> Person:
    return await matchable(api, learns="en", speaks=("ar",), timezone="Africa/Cairo")


async def ask(api: AsyncClient, who: Person) -> Any:
    return await api.post("/v1/me/matching/partner/start", headers=bearer(who))


async def befriend(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    first: Person,
    second: Person,
) -> uuid.UUID:
    """Both ask, are offered each other, and both say hello: their new partner room."""
    for who in (first, second):
        await wait(api, who)
    introduction_id = await offer(sessions, redis, settings, first, second)
    assert (await answer(api, first, introduction_id, "accept")).status_code == 200
    done = await answer(api, second, introduction_id, "accept")
    assert done.status_code == 200, done.text
    assert done.json()["room_id"] is not None, done.text
    return uuid.UUID(done.json()["room_id"])


async def take_break(api: AsyncClient, who: Person, room_id: uuid.UUID, on: bool = True) -> Any:
    return await api.put(f"/v1/rooms/{room_id}/break", json={"on_break": on}, headers=bearer(who))


async def read_room(api: AsyncClient, who: Person, room_id: uuid.UUID) -> dict[str, Any]:
    response = await api.get(f"/v1/rooms/{room_id}", headers=bearer(who))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


async def places(engine: AsyncEngine, who: Person) -> dict[uuid.UUID, bool]:
    """Active partnerships, counting a break by either member."""
    from heloyu.modules.introductions.partners import partnerships

    async with AsyncSession(engine) as db:
        return {r.room_id: not r.on_break for r in (await partnerships(db, [uid(who)]))[uid(who)]}


async def open_rooms(engine: AsyncEngine, who: Person) -> set[uuid.UUID]:
    return set(await places(engine, who))


# --- starting and ending ----------------------------------------------------------------------------
async def test_a_break_starts_repeats_and_ends_and_only_its_owner_ends_it(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar = await sara_like(api), await her_kind(api)
    room_id = await befriend(api, sessions, redis, test_settings, sara, omar)
    for _ in range(2):  # repeating changes nothing
        assert (await take_break(api, sara, room_id)).status_code == 204
    mine, theirs = await read_room(api, sara, room_id), await read_room(api, omar, room_id)
    assert (mine["on_break"], mine["partner_on_break"]) == (True, False)
    assert (theirs["on_break"], theirs["partner_on_break"]) == (False, True)  # Omar sees Sara's break
    assert {m["person"]["user_id"]: m["on_break"] for m in theirs["members"]} == {
        str(uid(sara)): True,
        str(uid(omar)): False,
    }
    listed = next(
        i for i in (await api.get("/v1/rooms", headers=bearer(omar))).json() if i["id"] == str(room_id)
    )
    assert (listed["on_break"], listed["partner_on_break"]) == (False, True)
    summary = (await state(api, sara))["rooms"]
    assert [(item["id"], item["on_break"], item["partner_on_break"]) for item in summary] == [
        (str(room_id), True, False)
    ]

    # Omar can't end Sara's break: his own "I'm back" only says he isn't on one.
    assert (await take_break(api, omar, room_id, on=False)).status_code == 204
    assert (await read_room(api, sara, room_id))["on_break"] is True
    # Both may be on a break at once; the partnership is active again only when neither is.
    assert (await take_break(api, omar, room_id)).status_code == 204
    assert (await take_break(api, sara, room_id, on=False)).status_code == 204
    assert (await read_room(api, sara, room_id))["partner_on_break"] is True
    assert (await read_room(api, sara, room_id))["on_break"] is True
    assert (await places(engine, sara)) == {room_id: False}
    assert (await take_break(api, omar, room_id, on=False)).status_code == 204
    assert (await places(engine, sara)) == {room_id: True}
    assert (await places(engine, omar)) == {room_id: True}

    async with AsyncSession(engine) as db:
        events = list(
            await db.scalars(
                select(AuditEvent)
                .where(AuditEvent.subject_id == room_id, AuditEvent.action.like("partnership.break_%"))
                .order_by(AuditEvent.occurred_at)
            )
        )
    assert [(event.action, event.actor_id) for event in events] == [
        ("partnership.break_started", uid(sara)),
        ("partnership.break_started", uid(omar)),
        ("partnership.break_ready", uid(sara)),
        ("partnership.break_ended", uid(omar)),
    ]
    assert all(event.details == {} for event in events)  # no reason is asked or kept


async def test_only_members_may_take_a_break_and_a_circle_has_none(
    monkeypatch: pytest.MonkeyPatch,
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, stranger = await sara_like(api), await her_kind(api), await her_kind(api)
    room_id = await befriend(api, sessions, redis, test_settings, sara, omar)
    for path in (f"/v1/rooms/{room_id}/break", f"/v1/rooms/{uuid.uuid4()}/break"):
        refused = await api.put(path, json={"on_break": True}, headers=bearer(stranger))
        assert refused.status_code == 404
    assert (await api.put(f"/v1/rooms/{room_id}/break", json={"on_break": True})).status_code == 401
    bad = await api.put(f"/v1/rooms/{room_id}/break", json={"on_break": "yes", "x": 1}, headers=bearer(sara))
    assert bad.status_code == 422

    async with AsyncSession(engine) as db:  # a restricted account: 403, as for every room route
        user = await db.get(User, uid(omar))
        assert user is not None
        await safety.restrict(db, user, reason=ReportCategory.SPAM, message=None, ends_at=None, staff_id=None)
        await db.commit()
    restricted = await take_break(api, omar, room_id)
    assert restricted.status_code == 403
    assert restricted.json()["error"]["code"] == "account_restricted"

    assert (await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(sara))).status_code == 204
    assert (await take_break(api, sara, room_id)).status_code == 404  # a former member

    monkeypatch.setattr(test_settings, "circle_backup_days", 0)
    people, circle_id = await circle_room(api, engine, sessions, redis, test_settings)
    refused = await take_break(api, people[0], circle_id)
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "not_a_partnership"


# --- a new partner during a break -------------------------------------------------------------------
async def test_without_a_break_a_second_partner_is_refused(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    room_id = await befriend(api, sessions, redis, test_settings, sara, omar)
    refused = await ask(api, sara)
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "partner_active"
    assert (await state(api, sara))["room_for_another"] is False
    await wait(api, maya)
    async with sessions() as db:  # a request slipped in some other way still finds no place
        language_id = (await request_of(engine, maya)).language_id
        db.add(MatchRequest(user_id=uid(sara), format="partner", language_id=language_id))
        await db.commit()
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(sara), uid(maya)) is None
    # The former index is gone. Check the same single-seat rule under the person lock.
    monkey_limit = test_settings.model_copy(update={"circle_limit": 1})
    async with sessions() as db:
        other = Room(kind="circle", language_id=language_id, capacity=3)
        db.add(other)
        await db.flush()
        db.add(RoomMember(room_id=other.id, user_id=uid(sara), kind="circle"))
        await db.flush()
        with pytest.raises(AppError) as full:
            await service.start(db, redis, uid(sara), "circle", monkey_limit)
        assert full.value.code == "circles_full"
    assert await open_rooms(engine, sara) == {room_id}


async def test_during_a_break_each_may_meet_someone_new_but_only_after_asking(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    lina = await sara_like(api)
    room_id = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, room_id)).status_code == 204
    for who in (sara, omar):
        found = await state(api, who)
        assert (found["state"], found["room_for_another"], found["at_cap"]) == ("matched", True, False)

    await wait(api, maya)  # Maya fits Sara and is waiting; Lina (who would fit Maya) isn't yet
    await only_these_wait(sessions, maya)
    await service.run(sessions, redis, test_settings)  # nothing starts by itself: Sara didn't ask
    for who in (sara, omar):
        assert (await state(api, who))["introduction"] is None

    maya_room = await befriend(api, sessions, redis, test_settings, sara, maya)  # Sara asks first
    lina_room = await befriend(api, sessions, redis, test_settings, omar, lina)  # and so does Omar
    assert await open_rooms(engine, sara) == {room_id, maya_room}
    assert await open_rooms(engine, omar) == {room_id, lina_room}
    assert (await places(engine, sara)) == {room_id: False, maya_room: True}
    rooms = (await state(api, sara))["rooms"]
    assert [item["id"] for item in rooms] == [str(maya_room), str(room_id)]  # active first, the break below
    assert (await state(api, sara))["room"]["id"] == str(maya_room)


async def test_both_on_a_break_may_each_be_introduced(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya, lina = (
        await sara_like(api),
        await her_kind(api),
        await her_kind(api),
        await sara_like(api),
    )
    room_id = await befriend(api, sessions, redis, test_settings, sara, omar)
    for who in (sara, omar):
        assert (await take_break(api, who, room_id)).status_code == 204
    await befriend(api, sessions, redis, test_settings, sara, maya)
    await befriend(api, sessions, redis, test_settings, omar, lina)
    assert len(await open_rooms(engine, sara)) == len(await open_rooms(engine, omar)) == 2


async def test_repeated_breaks_have_no_total_limit(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara = await sara_like(api)
    rooms: list[uuid.UUID] = []
    for _ in range(8):  # a break from each partner in turn allows the next one
        if rooms:
            assert (await take_break(api, sara, rooms[-1])).status_code == 204
        rooms.append(await befriend(api, sessions, redis, test_settings, sara, await her_kind(api)))
    assert len(rooms) == 8
    assert (await take_break(api, sara, rooms[-1])).status_code == 204
    full = await state(api, sara)
    assert (full["room_for_another"], full["at_cap"]) == (True, False)

    sixth = await her_kind(api)
    await wait(api, sixth)
    async with sessions() as db:  # there is still room
        db.add(
            MatchRequest(
                user_id=uid(sara), format="partner", language_id=(await request_of(engine, sixth)).language_id
            )
        )
        await db.commit()
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(sara), uid(sixth)) is not None
    assert len(await open_rooms(engine, sara)) == 8
    assert (
        sum((await places(engine, sara)).values()) == 0
    )  # every partnership is on a break: none holds her place


async def test_a_lower_limit_in_settings_is_honoured_at_the_offer_and_at_the_final_yes(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara = await sara_like(api)
    first = await befriend(api, sessions, redis, test_settings, sara, await her_kind(api))
    test_settings.partner_limit = 2
    second = await befriend(api, sessions, redis, test_settings, sara, await her_kind(api))

    two = test_settings.model_copy(update={"partner_limit": 1})
    test_settings.partner_limit = 3
    third = await her_kind(api)
    for who in (sara, third):
        await wait(api, who)
    async with sessions() as db:
        assert await service.offer(db, redis, two, uid(sara), uid(third)) is None
    introduction_id = await offer(sessions, redis, test_settings, sara, third)  # offered under a cap of 5
    assert (await answer(api, third, introduction_id, "accept")).status_code == 200
    async with sessions() as db:  # the cap is lowered before Sara's final yes
        closed = await service.respond(db, redis, two, uid(sara), introduction_id, True)
        await db.commit()
    assert closed.state == "cancelled"
    assert await open_rooms(engine, sara) == {first, second}


async def test_a_higher_limit_in_settings_is_honoured_at_the_offer_and_at_the_final_yes(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """The offer and the final yes count places with the settings they are given, in every check (review
    finding: the hard-filter pass used to read the process settings and refuse first)."""
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    await befriend(api, sessions, redis, test_settings, sara, omar)  # active, no break
    two = test_settings.model_copy(update={"partner_limit": 2})
    await wait(api, maya)
    language_id = (await request_of(engine, maya)).language_id
    async with sessions() as db:  # Sara's ask, as a limit of 2 would allow it
        db.add(MatchRequest(user_id=uid(sara), format="partner", language_id=language_id))
        await db.commit()
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(sara), uid(maya)) is None  # limit 1
    async with sessions() as db:
        made = await service.offer(db, redis, two, uid(sara), uid(maya))
        assert made is not None
        await db.commit()
    assert (await answer(api, maya, made.id, "accept")).status_code == 200
    async with sessions() as db:
        done = await service.respond(db, redis, two, uid(sara), made.id, True)
        await db.commit()
    assert done.state == "accepted"
    assert len(await open_rooms(engine, sara)) == 2
    assert sum((await places(engine, sara)).values()) == 2


async def test_a_second_introduction_never_opens_so_two_final_yeses_cannot_race_to_the_cap(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """Sara has four partnerships, all on a break, and an open introduction with X: that is five. A second
    offer (to Y) is refused while it is open, so there is never a second final yes to race the first."""
    sara = await sara_like(api)
    for _ in range(4):
        room_id = await befriend(api, sessions, redis, test_settings, sara, await her_kind(api))
        assert (await take_break(api, sara, room_id)).status_code == 204
    x, y = await her_kind(api), await her_kind(api)
    for who in (sara, x, y):
        await wait(api, who)
    introduction_id = await offer(sessions, redis, test_settings, sara, x)
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(sara), uid(y)) is None
    assert (await answer(api, x, introduction_id, "accept")).status_code == 200
    assert (await answer(api, sara, introduction_id, "accept")).json()["state"] == "accepted"
    assert len(await open_rooms(engine, sara)) == 5
    async with sessions() as db:  # and now the cap refuses Y outright
        assert await service.offer(db, redis, test_settings, uid(sara), uid(y)) is None


async def test_two_offers_at_once_never_pass_the_cap(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """Sara has four partnerships, all on a break: one place left. Two offers on separate connections at
    the same moment give exactly one introduction, and its final yes is the fifth partnership."""
    sara = await sara_like(api)
    rooms: list[uuid.UUID] = []
    for _ in range(4):
        rooms.append(await befriend(api, sessions, redis, test_settings, sara, await her_kind(api)))
        assert (await take_break(api, sara, rooms[-1])).status_code == 204
    x, y = await her_kind(api), await her_kind(api)
    for who in (sara, x, y):
        await wait(api, who)

    async def attempt(other: Person) -> uuid.UUID | None:
        async with sessions() as db:
            made = await service.offer(db, redis, test_settings, uid(sara), uid(other))
            await db.commit()
            return made.id if made else None

    made = [found for found in await asyncio.gather(attempt(x), attempt(y)) if found is not None]
    assert len(made) == 1
    other = x if (await state(api, x))["introduction"] else y
    assert (await answer(api, other, made[0], "accept")).status_code == 200
    final = await answer(api, sara, made[0], "accept")
    assert final.json()["state"] == "accepted", final.text
    assert len(await open_rooms(engine, sara)) == 5
    assert (await state(api, sara))["at_cap"] is False


# --- ending a break -----------------------------------------------------------------------------------
async def test_the_place_moves_with_every_change(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """Sara returns to Omar while also partnered with Maya, then takes a break from Maya: Omar's
    partnership now holds Sara's place."""
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    with_omar = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, with_omar)).status_code == 204
    with_maya = await befriend(api, sessions, redis, test_settings, sara, maya)
    assert await places(engine, sara) == {with_omar: False, with_maya: True}
    assert await places(engine, omar) == {with_omar: False}

    assert (await take_break(api, sara, with_omar, False)).status_code == 409
    test_settings.partner_limit = 2
    assert (await take_break(api, sara, with_omar, False)).status_code == 204
    assert (await take_break(api, omar, with_omar, False)).status_code == 204
    assert await places(engine, sara) == {with_omar: True, with_maya: True}
    assert await places(engine, omar) == {with_omar: True}  # but it holds Omar's
    assert (await state(api, sara))["room_for_another"] is False  # two active partners: over the limit

    assert (await take_break(api, sara, with_maya)).status_code == 204
    assert await places(engine, sara) == {with_omar: True, with_maya: False}
    assert await places(engine, maya) == {with_maya: False}

    assert (await api.post(f"/v1/rooms/{with_omar}/leave", headers=bearer(sara))).status_code == 204
    assert await places(engine, sara) == {with_maya: False}  # still on a break from Maya
    assert (await take_break(api, sara, with_maya, on=False)).status_code == 204
    assert (await take_break(api, maya, with_maya, False)).status_code == 204
    assert await places(engine, sara) == {with_maya: True}
    assert await places(engine, maya) == {with_maya: True}


async def pending_search(engine: AsyncEngine, person_id: uuid.UUID) -> uuid.UUID:
    # Identify the live search before acting. A WSL clock adjustment can reorder created_at.
    async with AsyncSession(engine) as db:
        return (
            await db.scalars(
                select(MatchRequest.id).where(
                    MatchRequest.user_id == person_id,
                    MatchRequest.format == "partner",
                    MatchRequest.state.in_(("paused", "waiting")),
                )
            )
        ).one()


async def search_state(engine: AsyncEngine, request_id: uuid.UUID) -> str:
    async with AsyncSession(engine) as db:
        row = await db.get(MatchRequest, request_id)
        assert row is not None
        return row.state


@pytest.mark.parametrize("phones", [True, False])
async def test_several_breaks_ending_together_keep_every_partnership_and_close_the_search(
    phones: bool,
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    with_omar = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, with_omar)).status_code == 204
    with_maya = await befriend(api, sessions, redis, test_settings, sara, maya)
    assert (await take_break(api, sara, with_maya)).status_code == 204
    for person, room in [(omar, with_omar), (maya, with_maya)]:
        assert (await take_break(api, person, room)).status_code == 204
        assert (await take_break(api, person if phones else sara, room, False)).status_code == 204
    await wait(api, sara)  # Sara looks for a third
    assert (await state(api, sara))["state"] == "waiting"

    search_id = await pending_search(engine, uid(sara))

    results = await asyncio.gather(
        take_break(api, sara if phones else omar, with_omar, False),
        take_break(api, sara if phones else maya, with_maya, False),
    )
    assert sorted(x.status_code for x in results) == ([204, 409] if phones else [204, 204])

    assert await open_rooms(engine, sara) == {with_omar, with_maya}  # nobody lost a partnership
    assert sum((await places(engine, sara)).values()) == 1
    assert await search_state(engine, search_id) == "cancelled"  # no search that can't succeed
    found = await state(api, sara)
    assert (found["state"], found["room_for_another"]) == ("matched", False)
    newcomer = await her_kind(api)
    await wait(api, newcomer)
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(sara), uid(newcomer)) is None
    assert (await ask(api, sara)).status_code == 409


async def test_a_break_waits_while_an_introduction_is_open_and_it_still_becomes_a_partnership(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya, lina = (
        await sara_like(api),
        await her_kind(api),
        await her_kind(api),
        await sara_like(api),
    )
    with_omar = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, with_omar)).status_code == 204
    with_lina = await befriend(api, sessions, redis, test_settings, omar, lina)  # Omar already has another
    test_settings.partner_limit = 5
    for _ in range(4):
        await befriend(api, sessions, redis, test_settings, sara, await her_kind(api))
    for who in (sara, maya):
        await wait(api, who)
    search_id = await pending_search(engine, uid(sara))
    introduction_id = await offer(sessions, redis, test_settings, sara, maya)

    denied = await take_break(api, sara, with_omar, False)
    assert denied.status_code == 409
    assert denied.json()["error"]["code"] == "answer_introduction"
    assert await search_state(engine, search_id) == "waiting"
    assert (await state(api, sara))["introduction"]["id"] == str(introduction_id)  # the introduction stays
    assert await open_rooms(engine, omar) == {with_omar, with_lina}

    assert (await answer(api, maya, introduction_id, "accept")).status_code == 200
    final = await answer(api, sara, introduction_id, "accept")
    assert final.json()["state"] == "accepted", final.text  # Maya isn't let down
    with_maya = uuid.UUID(final.json()["room_id"])
    assert {with_omar, with_maya} <= await open_rooms(engine, sara)
    assert len(await open_rooms(engine, sara)) == 6
    assert sum((await places(engine, sara)).values()) == 5
    assert (await places(engine, maya)) == {with_maya: True}


async def test_a_break_ending_at_the_same_moment_as_a_final_yes(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """Separate connections, one lock order: both succeed, in either order, with no deadlock."""
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    with_omar = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, with_omar)).status_code == 204
    for who in (sara, maya):
        await wait(api, who)
    introduction_id = await offer(sessions, redis, test_settings, sara, maya)
    assert (await answer(api, maya, introduction_id, "accept")).status_code == 200

    async def final_yes() -> str:
        async with sessions() as db:
            done = await service.respond(db, redis, test_settings, uid(sara), introduction_id, True)
            await db.commit()
            return done.state

    async def back() -> None:
        async with sessions() as db:
            with pytest.raises(AppError) as denied:
                await breaks.set_break(db, redis, test_settings, uid(sara), with_omar, False)
            assert denied.value.code in {"partner_active", "answer_introduction"}
            await db.commit()

    outcome, _ = await asyncio.wait_for(asyncio.gather(final_yes(), back()), timeout=30)
    assert outcome == "accepted"
    assert len(await open_rooms(engine, sara)) == 2
    assert await open_rooms(engine, omar) == {with_omar}
    sara_places = await places(engine, sara)
    assert sum(sara_places.values()) == 1


async def test_both_with_other_partners_ending_their_breaks_at_once(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """Sara and Omar are both on a break and each has met someone new (Maya, Lina). Both come back at the
    same moment on separate connections: no deadlock, nobody loses a partnership, and the newer
    partnerships keep the places (a return never takes a place back)."""
    sara, omar = await sara_like(api), await her_kind(api)
    maya = await her_kind(api)
    lina = await sara_like(api)  # fits Omar, never Sara
    together = await befriend(api, sessions, redis, test_settings, sara, omar)
    for who in (sara, omar):
        assert (await take_break(api, who, together)).status_code == 204
    with_maya = await befriend(api, sessions, redis, test_settings, sara, maya)
    with_lina = await befriend(api, sessions, redis, test_settings, omar, lina)

    async def back(who: Person) -> None:
        async with sessions() as db:
            with pytest.raises(AppError) as denied:
                await breaks.set_break(db, redis, test_settings, uid(who), together, False)
            assert denied.value.code == "partner_active"
            await db.commit()

    await asyncio.wait_for(asyncio.gather(back(sara), back(omar)), timeout=30)
    assert await places(engine, sara) == {together: False, with_maya: True}
    assert await places(engine, omar) == {together: False, with_lina: True}
    room = await read_room(api, sara, together)
    assert (room["on_break"], room["partner_on_break"]) == (True, True)
    for who in (sara, omar):
        assert (await state(api, who))["room_for_another"] is False


async def test_asking_at_the_moment_a_break_ends_never_leaves_a_search_that_cannot_succeed(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """Sara asks for someone new on her own connection while, on another, her break ends. Whichever goes
    first, she ends with no waiting request: either the ask is refused or the break end closes it."""
    sara, omar = await sara_like(api), await her_kind(api)
    room_id = await befriend(api, sessions, redis, test_settings, sara, omar)
    for _ in range(4):
        assert (await take_break(api, sara, room_id)).status_code == 204
        assert (await take_break(api, omar, room_id)).status_code == 204
        assert (await take_break(api, omar, room_id, False)).status_code == 204

        async def ask_now() -> str:
            async with sessions() as db:
                try:
                    await service.start(db, redis, uid(sara), "partner", test_settings)
                except AppError as error:  # the refusal, 409 partner_active
                    return error.code
                await db.commit()
                return "asked"

        async def back() -> None:
            async with sessions() as db:
                await breaks.set_break(db, redis, test_settings, uid(sara), room_id, False)
                await db.commit()

        asked, _ = await asyncio.wait_for(asyncio.gather(ask_now(), back()), timeout=30)
        assert asked in ("asked", "partner_active")
        async with AsyncSession(engine) as db:
            assert not await db.scalar(
                select(func.count())
                .select_from(MatchRequest)
                .where(
                    MatchRequest.user_id == uid(sara),
                    MatchRequest.format == "partner",
                    MatchRequest.state.in_(("waiting", "paused")),
                )
            )


async def test_resuming_a_paused_search_with_an_active_partner_is_refused(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    """A paused request that outlived its place (written straight to the database here) is not resumed:
    the answer is the same 409 as a new ask, and the request stays paused."""
    sara, omar = await sara_like(api), await her_kind(api)
    await befriend(api, sessions, redis, test_settings, sara, omar)
    language_id = (await request_of(engine, sara)).language_id
    async with sessions() as db:
        db.add(
            MatchRequest(
                user_id=uid(sara),
                format="partner",
                language_id=language_id,
                state="paused",
                paused_reason="self",
            )
        )
        await db.commit()
    search_id = await pending_search(engine, uid(sara))
    refused = await ask(api, sara)
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "partner_active"
    assert await search_state(engine, search_id) == "paused"


# --- several partners: endings ------------------------------------------------------------------------
async def test_with_two_partners_ending_or_leaving_one_closes_only_that_room(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya, lina = (
        await sara_like(api),
        await her_kind(api),
        await her_kind(api),
        await her_kind(api),
    )
    with_omar = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, with_omar)).status_code == 204
    with_maya = await befriend(api, sessions, redis, test_settings, sara, maya)

    guess = await api.post("/v1/me/partnership/end", headers=bearer(sara))
    assert guess.status_code == 409
    assert guess.json()["error"]["code"] == "several_partnerships"
    strange = await api.post(
        "/v1/me/partnership/end", json={"room_id": str(uuid.uuid4())}, headers=bearer(sara)
    )
    assert strange.status_code == 404
    ended = await api.post("/v1/me/partnership/end", json={"room_id": str(with_maya)}, headers=bearer(sara))
    assert ended.status_code == 204
    assert await open_rooms(engine, sara) == {with_omar}
    assert await open_rooms(engine, maya) == set()
    assert (await read_room(api, sara, with_omar))["on_break"] is True  # the other break is untouched

    assert (await take_break(api, sara, with_omar)).status_code == 204  # still on it: idempotent
    with_lina = await befriend(api, sessions, redis, test_settings, sara, lina)
    assert (await api.post(f"/v1/rooms/{with_omar}/leave", headers=bearer(sara))).status_code == 204
    assert await open_rooms(engine, sara) == {with_lina}
    assert await places(engine, sara) == {with_lina: True}
    assert await places(engine, omar) == {}
    async with AsyncSession(engine) as db:  # ending clears the break
        assert (
            await db.scalar(
                select(func.count()).where(
                    RoomMember.room_id == with_omar, RoomMember.on_break_at.is_not(None)
                )
            )
            == 0
        )
    # The old route still works with a single partnership.
    assert (await api.post("/v1/me/partnership/end", headers=bearer(sara))).status_code == 204
    assert await open_rooms(engine, sara) == set()


# --- safety during a break ----------------------------------------------------------------------------
async def test_a_block_during_a_break_ends_it_and_gives_the_place_back(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    with_omar = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, with_omar)).status_code == 204
    with_maya = await befriend(api, sessions, redis, test_settings, sara, maya)
    test_settings.partner_limit = 2
    assert (await take_break(api, sara, with_omar, on=False)).status_code == 204
    assert (await take_break(api, omar, with_omar, False)).status_code == 204
    assert await places(engine, sara) == {with_omar: True, with_maya: True}

    blocked = await api.post("/v1/blocks", json={"user_id": str(uid(maya))}, headers=bearer(sara))
    assert blocked.status_code == 204
    assert await open_rooms(engine, sara) == {with_omar}
    assert await places(engine, sara) == {with_omar: True}  # the place moves back to Omar
    assert (await api.get(f"/v1/rooms/{with_maya}", headers=bearer(maya))).status_code == 404


async def test_deletion_and_restriction_during_a_break(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    with_omar = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, omar, with_omar)).status_code == 204  # Omar's break this time
    with_maya = await befriend(api, sessions, redis, test_settings, sara, maya)
    assert await places(engine, sara) == {with_omar: False, with_maya: True}

    async with AsyncSession(engine) as db:  # Maya's account is deleted while Sara's other partner rests
        await service.on_deletion(db, uid(maya))
        await db.commit()
    assert await open_rooms(engine, sara) == {with_omar}
    assert await places(engine, sara) == {with_omar: False}  # still Omar's break: no place held
    assert (await read_room(api, sara, with_omar))["partner_on_break"] is True

    async with AsyncSession(engine) as db:  # a restricted partner is hidden and shut out, break or not
        user = await db.get(User, uid(omar))
        assert user is not None
        await safety.restrict(db, user, reason=ReportCategory.SPAM, message=None, ends_at=None, staff_id=None)
        await db.commit()
    seen = await read_room(api, sara, with_omar)
    assert [member["person"]["user_id"] for member in seen["members"]] == [str(uid(sara))]
    assert seen["partner_on_break"] is False  # nothing about a hidden person, their break included
    summary = (await state(api, sara))["rooms"]  # and the same in /v1/me/matching (review finding)
    assert [(room["id"], room["partner_on_break"]) for room in summary] == [(str(with_omar), False)]
    assert (await take_break(api, omar, with_omar, on=False)).status_code == 403


async def test_a_break_never_changes_pause_mute_or_close(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar = await sara_like(api), await her_kind(api)
    room_id = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (
        await api.put(f"/v1/rooms/{room_id}/mute", json={"muted": True}, headers=bearer(sara))
    ).status_code == 204
    close = await api.put(
        f"/v1/rooms/{room_id}/people/{uid(omar)}/close", json={"close": True}, headers=bearer(sara)
    )
    assert close.status_code == 204
    for on in (True, False):
        assert (await take_break(api, sara, room_id, on)).status_code == 204
        if not on:
            assert (await take_break(api, omar, room_id, False)).status_code == 204
        seen = await read_room(api, sara, room_id)
        assert seen["muted"] is True
        async with AsyncSession(engine) as db:
            settings_row = await db.get(UserSettings, uid(sara))
            assert settings_row is None or settings_row.matching_paused is False
            assert (
                await db.scalar(
                    select(func.count()).where(
                        CloseGrant.owner_id == uid(sara),
                        CloseGrant.viewer_id == uid(omar),
                        CloseGrant.revoked_at.is_(None),
                    )
                )
                == 1
            )
    paused = await api.patch("/v1/me/settings", json={"matching_paused": True}, headers=bearer(sara))
    assert paused.status_code == 200
    assert (await read_room(api, sara, room_id))["on_break"] is False  # and the pause never starts a break
    unmuted = await api.put(f"/v1/rooms/{room_id}/mute", json={"muted": False}, headers=bearer(sara))
    assert unmuted.status_code == 204
    assert (await read_room(api, omar, room_id))["partner_on_break"] is False


# --- privacy --------------------------------------------------------------------------------------------
async def test_no_response_tells_a_partner_about_the_others_other_partners(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya, lina = (
        await sara_like(api),
        await her_kind(api),
        await her_kind(api),
        await sara_like(api),
    )
    with_omar = await befriend(api, sessions, redis, test_settings, sara, omar)
    for who in (sara, omar):
        assert (await take_break(api, who, with_omar)).status_code == 204
    with_maya = await befriend(api, sessions, redis, test_settings, sara, maya)
    with_lina = await befriend(api, sessions, redis, test_settings, omar, lina)
    async with AsyncSession(engine) as db:
        first = await db.scalar(
            select(Introduction.id)
            .join(Room, Room.introduction_id == Introduction.id)
            .where(Room.id == with_omar)
        )

    async def everything(who: Person) -> str:
        responses = [
            await api.get("/v1/me/matching", headers=bearer(who)),
            await api.get("/v1/rooms", headers=bearer(who)),
            await api.get(f"/v1/rooms/{with_omar}", headers=bearer(who)),
            await api.get(f"/v1/introductions/{first}", headers=bearer(who)),
        ]
        assert all(response.status_code == 200 for response in responses)
        return " ".join(response.text for response in responses)

    seen_by_omar = await everything(omar)
    seen_by_sara = await everything(sara)
    for secret in (str(uid(maya)), str(with_maya)):
        assert secret not in seen_by_omar
    for secret in (str(uid(lina)), str(with_lina)):
        assert secret not in seen_by_sara
    # Omar's room view says nothing about how many partners Sara has.
    partner_room = await read_room(api, omar, with_omar)
    assert partner_room["circle_kind"] is None
    assert partner_room["missing_language"] is None
    assert partner_room["second_language"] is None
    assert partner_room["opening_translations"] == {}
    assert set(partner_room.keys()) == {
        "ready",
        "partner_ready",
        "circle_kind",
        "missing_language",
        "second_language",
        "opening_translations",
        "id",
        "kind",
        "language",
        "member_count",
        "capacity",
        "members",
        "opening_question",
        "muted",
        "on_break",
        "partner_on_break",
        "created_at",
        "joined_at",
        "context",
    }


async def test_five_partners_then_breaks_and_lowering_limit(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    test_settings.partner_limit = 5

    me = await sara_like(api)
    others = [await her_kind(api) for _ in range(7)]
    rooms = []
    for person in others[:5]:
        rooms.append(await befriend(api, sessions, redis, test_settings, me, person))
        assert not (await state(api, me))["introduction"]
    assert (await ask(api, me)).json()["error"]["code"] == "partner_active"
    for index in range(2):
        assert (await take_break(api, me, rooms[index])).status_code == 204
        rooms.append(await befriend(api, sessions, redis, test_settings, me, others[index + 5]))
    assert (await ask(api, me)).json()["error"]["code"] == "partner_active"
    assert (await take_break(api, me, rooms[0], False)).status_code == 409
    test_settings.partner_limit = 3
    matching = (await api.get("/v1/me/matching", headers=bearer(me))).json()
    assert matching["partner_limit"] == 3
    assert set(matching) == {"partner_limit", "circle_limit", "ready", "available", "formats"}
    assert (await take_break(api, me, rooms[0], False)).status_code == 409
    assert await open_rooms(engine, me) == set(rooms)
    assert (await ask(api, me)).status_code == 409


@pytest.mark.parametrize("deletion", [True, False])
async def test_restored_account_cannot_bypass_limit(
    deletion: bool,
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    from datetime import timedelta

    from heloyu.infrastructure.models import utcnow
    from heloyu.modules.accounts.models import AccountStatus
    from heloyu.modules.privacy import service as privacy
    from heloyu.modules.privacy.models import AccountDeletion

    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    room = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, room)).status_code == 204
    await befriend(api, sessions, redis, test_settings, sara, maya)
    async with sessions() as db:
        user = await db.get(User, uid(sara))
        assert user is not None
        if deletion:
            db.add(
                AccountDeletion(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    previous_status=user.status,
                    requested_at=utcnow(),
                    scheduled_for=utcnow() + timedelta(days=7),
                )
            )
            user.status = AccountStatus.DELETION_PENDING
            await db.flush()
            await privacy.cancel_deletion(db, user)
        else:
            restriction = await safety.restrict(
                db, user, reason=ReportCategory.SPAM, message=None, ends_at=None, staff_id=None
            )
            await safety.lift(db, restriction, why="expired")
        await db.commit()
    assert (await take_break(api, sara, room, False)).status_code == 409
    assert sum((await places(engine, sara)).values()) == 1


async def test_offer_races_partner_ready(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    room = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, room)).status_code == 204
    assert (await take_break(api, sara, room, False)).status_code == 204
    for who in (sara, maya):
        await wait(api, who)

    async def race() -> bool:
        async with sessions() as db:
            made = await service.offer(db, redis, test_settings, uid(sara), uid(maya))
            await db.commit()
            return made is not None

    made, response = await asyncio.gather(race(), take_break(api, omar, room, False))
    assert response.status_code == 204
    assert int(made) + sum((await places(engine, sara)).values()) == 1
    assert (await read_room(api, omar, room))["ready"] == made


async def test_ready_can_be_withdrawn_and_lost_place_is_private(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    sara, omar, maya = await sara_like(api), await her_kind(api), await her_kind(api)
    room = await befriend(api, sessions, redis, test_settings, sara, omar)
    assert (await take_break(api, sara, room)).status_code == 204
    assert (await take_break(api, sara, room, False)).status_code == 204
    assert (await read_room(api, omar, room))["partner_ready"]
    assert (
        await api.put(
            f"/v1/rooms/{room}/break", json={"on_break": False, "withdraw": True}, headers=bearer(sara)
        )
    ).status_code == 204
    assert not (await read_room(api, omar, room))["partner_ready"]
    assert (await take_break(api, sara, room, False)).status_code == 204
    second = await befriend(api, sessions, redis, test_settings, sara, maya)
    assert (await take_break(api, omar, room, False)).status_code == 204
    waiting = await read_room(api, omar, room)
    assert waiting["ready"] is True
    assert waiting["partner_ready"] is False
    assert str(uid(maya)) not in str(waiting)
    assert (await read_room(api, sara, room))["partner_ready"]
    assert (await take_break(api, sara, second)).status_code == 204
    assert await places(engine, sara) == {room: False, second: False}
    assert (await take_break(api, sara, room, False)).status_code == 204
    assert await places(engine, sara) == {room: True, second: False}
