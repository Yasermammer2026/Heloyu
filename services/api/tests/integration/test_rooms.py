"""Rooms against the real test database, Redis and storage (4.6).

Acceptance (docs/phase-4-status.md, 4.6): a room lists only its current members, each exactly as their
own tiers allow, with their hellos, the opening question in the viewer's language, the room's language,
each member's level and the real member count; local time only when both people chose to show it; Mute
is private and idempotent; Leave ends access at once (a partner room ends the partnership, a circle
carries on and the last one out closes it); Close is granted and removed per person and the visibility
policy honours it on the next read; everyone else, former, blocked, restricted and deleted members
included, gets 404 for everything in the room, photos too; reports can name the room, the introduction
or the hello, and the hello is kept as it read.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu.core.config import Settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import User
from heloyu.modules.introductions import circles, service
from heloyu.modules.introductions.relationships import Relationships
from heloyu.modules.rooms.models import CloseGrant, Room, RoomMember
from heloyu.modules.safety.models import Report, ReportCategory
from tests.integration.test_circles import circle_of, learners, say
from tests.integration.test_introductions import introduced, only_these_wait, partners, state
from tests.integration.test_matching import matchable, uid
from tests.integration.test_photos import jpeg, upload
from tests.support.accounts import bearer


@pytest.fixture(autouse=True)
def immediate_circles(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(test_settings, "circle_backup_days", 0)


pytestmark = [
    pytest.mark.usefixtures("retire_new_people"),
    pytest.mark.integration,
    pytest.mark.covers("introductions", "safety", "profiles", "privacy"),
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


async def room(api: AsyncClient, who: Person, room_id: uuid.UUID, locale: str = "en") -> Any:
    return await api.get(f"/v1/rooms/{room_id}", params={"locale": locale}, headers=bearer(who))


def paths(room_id: uuid.UUID, other: uuid.UUID) -> list[tuple[str, str, dict[str, Any] | None]]:
    """Every route in a room."""
    return [
        ("GET", f"/v1/rooms/{room_id}", None),
        ("PUT", f"/v1/rooms/{room_id}/mute", {"muted": True}),
        ("PUT", f"/v1/rooms/{room_id}/people/{other}/close", {"close": True}),
        ("GET", f"/v1/rooms/{room_id}/people/{other}/photo", None),
        ("POST", f"/v1/rooms/{room_id}/leave", None),
    ]


async def shut_out(api: AsyncClient, who: Person, room_id: uuid.UUID, other: uuid.UUID) -> None:
    for method, path, body in paths(room_id, other):
        response = await api.request(method, path, json=body, headers=bearer(who))
        assert response.status_code == 404, (method, path, response.text)
    listed = await api.get("/v1/rooms", headers=bearer(who))
    assert str(room_id) not in {item["id"] for item in listed.json()}


async def circle_room(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
) -> tuple[list[Person], uuid.UUID]:
    async with AsyncSession(engine) as db:  # another test's open circle would take these people first
        await db.execute(
            update(Room).where(Room.kind == "circle", Room.closed_at.is_(None)).values(closed_at=utcnow())
        )
        await db.commit()
    people = await learners(api, 3)
    await only_these_wait(sessions, *people)
    assert await circles.run(sessions, redis, settings) == 1
    introduction_id = await circle_of(engine, people[0])
    assert introduction_id is not None
    for who in people:
        assert (await say(api, who, introduction_id)).status_code == 200
    return people, uuid.UUID((await state(api, people[0], "circle"))["room"]["id"])


async def settings_patch(api: AsyncClient, who: Person, **changes: Any) -> dict[str, Any]:
    response = await api.patch("/v1/me/settings", json=changes, headers=bearer(who))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


# --- reading a room -------------------------------------------------------------------------------------
async def test_a_partner_room_shows_both_people_as_allowed_their_hellos_and_an_opening_question(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    saved = await api.put("/v1/me/hello", json={"text": "أحب الطبخ والمشي 🌿"}, headers=bearer(omar))
    assert saved.status_code == 200, saved.text
    listed = await api.get("/v1/rooms", headers=bearer(lina))
    assert listed.status_code == 200
    [item] = [entry for entry in listed.json() if entry["id"] == str(room_id)]
    assert (item["kind"], item["member_count"], item["muted"]) == ("partner", 2, False)
    assert [person["user_id"] for person in item["others"]] == [str(uid(omar))]

    english = await room(api, lina, room_id)
    assert english.status_code == 200, english.text
    body = english.json()
    assert (body["kind"], body["capacity"], body["member_count"]) == ("partner", 2, 2)
    assert body["language"]["code"] in {"ar", "en"}  # an exchange: each member's own is in `learning`
    mine = next(member for member in body["members"] if member["me"])
    theirs = next(member for member in body["members"] if not member["me"])
    assert mine["learning"] == {"code": "ar", "level": "b1"}
    assert theirs["learning"] == {"code": "en", "level": "b1"}
    assert theirs["person"]["hello"] == "أحب الطبخ والمشي 🌿"
    assert theirs["person"]["photo_shown"] is False
    assert "days" not in {line["field"] for line in theirs["person"]["lines"]}  # Close only
    assert (theirs["close"], theirs["time_zone"]) == (False, None)
    for key in ("score", "rules_version", "facts", "email"):
        assert key not in body

    arabic = (await room(api, omar, room_id, "ar")).json()
    assert arabic["opening_question"]["id"] == body["opening_question"]["id"]  # one question for the room
    assert arabic["opening_question"]["text"] != body["opening_question"]["text"]
    assert any("\u0600" <= char <= "\u06ff" for char in arabic["opening_question"]["text"])


async def test_local_time_shows_only_when_both_people_chose_to_show_it(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    assert (await settings_patch(api, lina))["share_local_time"] is False  # off by default

    def zone_of_other(body: dict[str, Any]) -> Any:
        return next(member for member in body["members"] if not member["me"])["time_zone"]

    assert (await settings_patch(api, lina, share_local_time=True))["share_local_time"] is True
    assert zone_of_other((await room(api, lina, room_id)).json()) is None  # Omar hasn't chosen it
    await settings_patch(api, omar, share_local_time=True)
    assert zone_of_other((await room(api, lina, room_id)).json()) == "Africa/Cairo"
    assert zone_of_other((await room(api, omar, room_id)).json()) == "Europe/Dublin"
    await settings_patch(api, lina, share_local_time=False)
    assert zone_of_other((await room(api, omar, room_id)).json()) is None  # taking it back hides both


async def test_rooms_need_a_signed_in_active_account_and_outsiders_get_404_for_everything(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    assert (await upload(api, omar, jpeg())).status_code == 200
    await api.put("/v1/me/visibility/photo", json={"visibility": "matches"}, headers=bearer(omar))
    outsider = await matchable(api)
    for method, path, body in paths(room_id, uid(omar)):
        assert (await api.request(method, path, json=body)).status_code == 401, path
    await shut_out(api, outsider, room_id, uid(omar))
    await shut_out(api, lina, uuid.uuid4(), uid(omar))
    # Still a room for its members afterwards: nothing above changed it.
    assert (await room(api, lina, room_id)).status_code == 200
    assert (await api.get("/v1/rooms", headers=bearer(outsider))).json() == []
    bad = await api.get(f"/v1/rooms/{room_id}", params={"locale": "not a locale"}, headers=bearer(lina))
    assert bad.status_code == 422


# --- mute, close, photos -----------------------------------------------------------------------------------
async def test_mute_is_private_and_idempotent(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    before = (await room(api, omar, room_id)).json()
    for _ in range(2):
        muted = await api.put(f"/v1/rooms/{room_id}/mute", json={"muted": True}, headers=bearer(lina))
        assert muted.status_code == 204
    assert (await room(api, lina, room_id)).json()["muted"] is True
    after = (await room(api, omar, room_id)).json()
    assert after["muted"] is False
    assert after["members"] == before["members"]  # Omar learns nothing
    unmuted = await api.put(f"/v1/rooms/{room_id}/mute", json={"muted": False}, headers=bearer(lina))
    assert unmuted.status_code == 204
    assert (await room(api, lina, room_id)).json()["muted"] is False
    nonsense = await api.put(f"/v1/rooms/{room_id}/mute", json={"muted": "yes", "x": 1}, headers=bearer(lina))
    assert nonsense.status_code == 422


async def test_close_is_granted_and_removed_per_person_and_honoured_on_the_next_read(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    close = f"/v1/rooms/{room_id}/people/{uid(omar)}/close"

    def lina_as_omar_sees_her(body: dict[str, Any]) -> dict[str, Any]:
        found: dict[str, Any] = next(member for member in body["members"] if not member["me"])["person"]
        return found

    assert "days" not in {
        line["field"] for line in lina_as_omar_sees_her((await room(api, omar, room_id)).json())["lines"]
    }
    for _ in range(2):
        granted = await api.put(close, json={"close": True}, headers=bearer(lina))
        assert granted.status_code == 204
    shown = lina_as_omar_sees_her((await room(api, omar, room_id)).json())
    assert "days" in {line["field"] for line in shown["lines"]}
    assert (
        next(member for member in (await room(api, lina, room_id)).json()["members"] if not member["me"])[
            "close"
        ]
        is True
    )
    async with AsyncSession(engine) as db:
        assert await Relationships(db).relationship(uid(lina), uid(omar)) == "close"
        assert await Relationships(db).relationship(uid(omar), uid(lina)) == "match"  # one way only
    for _ in range(2):
        removed = await api.put(close, json={"close": False}, headers=bearer(lina))
        assert removed.status_code == 204
    hidden = lina_as_omar_sees_her((await room(api, omar, room_id)).json())
    assert "days" not in {line["field"] for line in hidden["lines"]}
    async with AsyncSession(engine) as db:
        grants = (await db.scalars(select(CloseGrant).where(CloseGrant.owner_id == uid(lina)))).all()
    assert len(grants) == 1
    assert grants[0].revoked_at is not None  # kept for the record, no longer in force

    own = await api.put(
        f"/v1/rooms/{room_id}/people/{uid(lina)}/close", json={"close": True}, headers=bearer(lina)
    )
    assert own.status_code == 422
    outsider = await matchable(api)
    stranger = await api.put(
        f"/v1/rooms/{room_id}/people/{uid(outsider)}/close", json={"close": True}, headers=bearer(lina)
    )
    assert stranger.status_code == 404


async def test_a_room_photo_follows_the_owners_tier_and_is_never_cached(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    path = f"/v1/rooms/{room_id}/people/{uid(omar)}/photo"
    assert (await api.get(path, headers=bearer(lina))).status_code == 404  # no photo yet
    assert (await upload(api, omar, jpeg())).status_code == 200
    assert (await api.get(path, headers=bearer(lina))).status_code == 404  # Hidden by default
    await api.put("/v1/me/visibility/photo", json={"visibility": "close"}, headers=bearer(omar))
    assert (await api.get(path, headers=bearer(lina))).status_code == 404  # Close, not granted
    await api.put(f"/v1/rooms/{room_id}/people/{uid(lina)}/close", json={"close": True}, headers=bearer(omar))
    served = await api.get(path, headers=bearer(lina))
    assert served.status_code == 200
    assert served.headers["cache-control"] == "private, no-store"
    assert served.headers["content-type"] == "image/webp"
    assert (
        await api.get(f"/v1/rooms/{room_id}/people/{uid(lina)}/photo", headers=bearer(lina))
    ).status_code == 404
    listed = (await room(api, lina, room_id)).json()
    assert next(member for member in listed["members"] if not member["me"])["person"]["photo_shown"] is True


# --- leaving ---------------------------------------------------------------------------------------------
async def test_leaving_a_partner_room_ends_the_partnership_and_both_lose_it_at_once(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    left = await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(lina))
    assert left.status_code == 204
    for who, other in ((lina, omar), (omar, lina)):
        await shut_out(api, who, room_id, uid(other))  # former members: 404 for all of it
    async with AsyncSession(engine) as db:
        closed = await db.get(Room, room_id)
        assert closed is not None
        assert closed.closed_at is not None
        assert await Relationships(db).relationship(uid(lina), uid(omar)) == "none"
    async with sessions() as db:
        assert await service.offer(db, redis, test_settings, uid(lina), uid(omar)) is None


async def test_leaving_a_circle_keeps_it_for_the_others_and_the_last_one_out_closes_it(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    (first, second, third), room_id = await circle_room(api, engine, sessions, redis, test_settings)
    body = (await room(api, first, room_id)).json()
    assert (body["kind"], body["capacity"], body["member_count"]) == ("circle", 5, 3)
    assert (await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(first))).status_code == 204
    await shut_out(api, first, room_id, uid(second))
    remaining = (await room(api, second, room_id)).json()
    assert remaining["member_count"] == 2
    assert str(uid(first)) not in {member["person"]["user_id"] for member in remaining["members"]}
    async with AsyncSession(engine) as db:
        member = await db.get(RoomMember, (room_id, uid(first)))
        assert member is not None
        assert member.left_reason == "left"
        assert await Relationships(db).relationship(uid(second), uid(first)) == "none"
    for who in (second, third):
        assert (await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(who))).status_code == 204
    async with AsyncSession(engine) as db:
        closed = await db.get(Room, room_id)
        assert closed is not None
        assert closed.closed_at is not None


# --- safety --------------------------------------------------------------------------------------------
async def test_a_block_shuts_both_out_of_a_partner_room(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    blocked = await api.post("/v1/blocks", json={"user_id": str(uid(omar))}, headers=bearer(lina))
    assert blocked.status_code == 204
    for who, other in ((lina, omar), (omar, lina)):
        await shut_out(api, who, room_id, uid(other))


async def test_whoever_blocks_in_a_circle_loses_it_and_the_blocked_person_stays(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    (first, second, third), room_id = await circle_room(api, engine, sessions, redis, test_settings)
    blocked = await api.post("/v1/blocks", json={"user_id": str(uid(second))}, headers=bearer(first))
    assert blocked.status_code == 204
    await shut_out(api, first, room_id, uid(third))
    for who in (second, third):
        seen = (await room(api, who, room_id)).json()
        assert {member["person"]["user_id"] for member in seen["members"]} == {
            str(uid(second)),
            str(uid(third)),
        }


async def test_restricted_and_deleted_members_are_shut_out_and_not_shown(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    from heloyu.modules.safety import service as safety

    (first, second, third), room_id = await circle_room(api, engine, sessions, redis, test_settings)
    await upload(api, second, jpeg())
    await api.put("/v1/me/visibility/photo", json={"visibility": "matches"}, headers=bearer(second))
    photo = f"/v1/rooms/{room_id}/people/{uid(second)}/photo"
    assert (await api.get(photo, headers=bearer(first))).status_code == 200
    async with AsyncSession(engine) as db:
        user = await db.get(User, uid(second))
        assert user is not None
        await safety.restrict(
            db, user, reason=ReportCategory.HARASSMENT, message=None, ends_at=None, staff_id=None
        )
        await db.commit()
    restricted = await room(api, second, room_id)
    assert restricted.status_code == 403
    assert restricted.json()["error"]["code"] == "account_restricted"
    seen = (await room(api, first, room_id)).json()
    assert str(uid(second)) not in {member["person"]["user_id"] for member in seen["members"]}
    assert (await api.get(photo, headers=bearer(first))).status_code == 404
    listed = next(
        item
        for item in (await api.get("/v1/rooms", headers=bearer(first))).json()
        if item["id"] == str(room_id)
    )
    assert str(uid(second)) not in {person["user_id"] for person in listed["others"]}

    async with AsyncSession(engine) as db:
        await service.on_deletion(db, uid(third))
        await db.commit()
    after = (await room(api, first, room_id)).json()
    assert str(uid(third)) not in {member["person"]["user_id"] for member in after["members"]}


async def test_a_deleted_partner_closes_the_room_for_the_other(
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
    await shut_out(api, omar, room_id, uid(lina))


async def test_a_report_can_name_the_room_or_the_hello_and_keeps_the_hello_as_it_read(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, room_id = await partners(api, sessions, redis, test_settings)
    await api.put("/v1/me/hello", json={"text": "Say hi on my other app"}, headers=bearer(omar))

    async def report(**fields: Any) -> Any:
        payload = {"user_id": str(uid(omar)), "category": "spam", **fields}
        return await api.post("/v1/reports", json=payload, headers=bearer(lina))

    from_room = await report(context="room", room_id=str(room_id))
    assert from_room.status_code == 201, from_room.text
    from_hello = await report(context="hello", room_id=str(room_id))
    assert from_hello.status_code == 201
    await api.put("/v1/me/hello", json={"text": "Nothing to see"}, headers=bearer(omar))
    async with AsyncSession(engine) as db:
        rows = {
            row.context: row
            for row in await db.scalars(select(Report).where(Report.reporter_id == uid(lina)))
        }
    assert rows["room"].room_id == room_id
    assert rows["room"].hello_snapshot is None
    assert rows["hello"].hello_snapshot == "Say hi on my other app"  # a later edit can't hide it

    assert (await report(context="room")).status_code == 422
    assert (await report(context="introduction")).status_code == 422
    assert (await report(context="hello")).status_code == 422
    assert (await report(context="profile", room_id=str(room_id))).status_code == 422
    assert (await report(context="room", room_id=str(uuid.uuid4()))).status_code == 404
    outsider = await matchable(api)
    elsewhere = await api.post(
        "/v1/reports",
        json={"user_id": str(uid(outsider)), "category": "spam", "context": "room", "room_id": str(room_id)},
        headers=bearer(lina),
    )
    assert elsewhere.status_code == 404  # they were never in this room


async def test_a_report_can_name_an_introduction_both_were_in(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, introduction_id = await introduced(api, sessions, redis, test_settings)
    made = await api.post(
        "/v1/reports",
        json={
            "user_id": str(uid(omar)),
            "category": "spam",
            "context": "introduction",
            "introduction_id": str(introduction_id),
        },
        headers=bearer(lina),
    )
    assert made.status_code == 201, made.text
    elsewhere = await api.post(
        "/v1/reports",
        json={
            "user_id": str(uid(omar)),
            "category": "spam",
            "context": "introduction",
            "introduction_id": str(uuid.uuid4()),
        },
        headers=bearer(lina),
    )
    assert elsewhere.status_code == 404
