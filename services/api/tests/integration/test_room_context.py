"""A room's shared context against the real test database (CIR-09, requirements v1.2).

Acceptance (docs/phase-4-status.md, "4.6 v1.2: shared context in rooms"): the context is an explicit
allowlist (room id, kind, language, member ids with target language and level, interests every counted
member chose, safe facts); nothing private ever appears in it (marker text in private answers and AI tags);
a member counts only while the viewer may see them (blocked either way, restricted and deleted members are
left out); it is recomputed on every read (an edited interest, a member joining or leaving); withdrawing AI
consent changes nothing; the room id stays the same across mute, leave and refill; the room list loads
every context with the same number of queries; only current members may read it.
"""

import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import event, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu.core.config import Settings
from heloyu.core.errors import AppError
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import ConsentKind, ConsentRecord, User
from heloyu.modules.enrichment.models import ProfileEnrichment
from heloyu.modules.introductions import circles, service
from heloyu.modules.profiles.models import UserLanguage
from heloyu.modules.questions.models import ProfileAnswer
from heloyu.modules.rooms import service as rooms
from heloyu.modules.rooms.context import shared_contexts
from heloyu.modules.rooms.models import Room
from heloyu.modules.safety import service as safety
from heloyu.modules.safety.models import Block, ReportCategory
from tests.integration.test_circles import circle_of, say
from tests.integration.test_introductions import offer, only_these_wait, preferences, state, wait
from tests.integration.test_matching import matchable, uid
from tests.support.accounts import bearer


@pytest.fixture(autouse=True)
def immediate_circles(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(test_settings, "circle_backup_days", 0)


pytestmark = [
    pytest.mark.usefixtures("retire_new_people"),
    pytest.mark.integration,
    pytest.mark.covers("introductions", "profiles", "privacy", "safety"),
]

Person = dict[str, Any]
CONTEXT_KEYS = {
    "room_id",
    "kind",
    "language_code",
    "second_language_code",
    "circle_kind",
    "members",
    "shared_interests",
    "facts",
}
MARKER = "zzmarkerprivate"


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
    async with AsyncSession(engine) as db:
        await db.execute(
            update(Room).where(Room.kind == "circle", Room.closed_at.is_(None)).values(closed_at=utcnow())
        )
        await db.commit()


async def context(api: AsyncClient, who: Person, room_id: uuid.UUID) -> dict[str, Any]:
    response = await api.get(f"/v1/rooms/{room_id}", headers=bearer(who))
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()["context"]
    listed = await api.get("/v1/rooms", headers=bearer(who))
    assert [item["context"] for item in listed.json() if item["id"] == str(room_id)] == [found]
    return found


def ids(found: dict[str, Any]) -> set[str]:
    return {member["user_id"] for member in found["members"]}


async def partner_room(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    lina_interests: list[str],
    omar_interests: list[str],
) -> tuple[Person, Person, uuid.UUID]:
    lina = await matchable(api, interests=lina_interests)
    omar = await matchable(
        api, learns="en", speaks=("ar",), timezone="Africa/Cairo", interests=omar_interests
    )
    await wait(api, lina)
    await wait(api, omar)
    introduction_id = await offer(sessions, redis, settings, lina, omar)
    await say(api, lina, introduction_id)
    room_id = (await say(api, omar, introduction_id)).json()["room_id"]
    return lina, omar, uuid.UUID(room_id)


async def circle(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    interests: list[list[str]],
) -> tuple[list[Person], uuid.UUID]:
    people = []
    for chosen in interests:
        who = await matchable(api, learns="ar", speaks=("en",), interests=chosen)
        assert (await api.post("/v1/me/matching/circle/start", headers=bearer(who))).status_code == 200
        people.append(who)
    await only_these_wait(sessions, *people)
    assert await circles.run(sessions, redis, settings) == 1
    introduction_id = await circle_of(engine, people[0])
    assert introduction_id is not None
    for who in people:
        assert (await say(api, who, introduction_id)).status_code == 200
    return people, uuid.UUID((await state(api, people[0], "circle"))["room"]["id"])


# --- what is in it, and what never is ---------------------------------------------------------------------
async def test_the_context_is_a_strict_allowlist_and_nothing_private_reaches_it(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, room_id = await partner_room(
        api, sessions, redis, test_settings, ["food", "music", "books"], ["music", "food"]
    )
    # The mixed motivation answer now feeds a configurable profile line. Make it private too.
    hidden = await api.put("/v1/me/visibility/reason", json={"visibility": "hidden"}, headers=bearer(lina))
    assert hidden.status_code == 200
    async with AsyncSession(engine) as db:  # a private answer and AI tags, each carrying marker text
        await db.execute(
            update(ProfileAnswer)
            .where(ProfileAnswer.user_id == uid(lina))
            .values(state="answered", body=f"{MARKER} answer", choices=[MARKER])
        )
        for who in (lina, omar):
            db.add(ConsentRecord(user_id=uid(who), kind=ConsentKind.AI_PROFILE, source="settings"))
            db.add(
                ProfileEnrichment(
                    user_id=uid(who),
                    state="ready",
                    input_hash="x" * 64,
                    topics=[f"{MARKER}topic"],
                    communication=[f"{MARKER}style"],
                    motivations=[f"{MARKER}goal"],
                    partner_preferences=[f"{MARKER}pref"],
                )
            )
        await db.commit()

    for viewer in (lina, omar):
        response = await api.get(f"/v1/rooms/{room_id}", headers=bearer(viewer))
        assert MARKER not in response.text
        listed = await api.get("/v1/rooms", headers=bearer(viewer))
        assert MARKER not in listed.text
        found = response.json()["context"]
        assert set(found) == CONTEXT_KEYS
        assert found["room_id"] == str(room_id)
        assert found["kind"] == "partner"
        assert ids(found) == {str(uid(lina)), str(uid(omar))}
        for member in found["members"]:
            assert set(member) == {"user_id", "learning"}
        learning = {member["user_id"]: member["learning"] for member in found["members"]}
        assert learning[str(uid(lina))] == {"code": "ar", "level": "b1"}
        assert learning[str(uid(omar))] == {"code": "en", "level": "b1"}
        assert found["shared_interests"] == ["food", "music"]
        assert found["facts"] == [
            {"kind": "each_others_language", "value": None},
            {"kind": "interest", "value": "food"},
            {"kind": "interest", "value": "music"},
            {"kind": "mode", "value": "text"},
            {"kind": "time", "value": "evenings"},
        ]
        for word in ("gender", "country", "university", "time_zone", "timezone", "score", "motivation"):
            assert word not in str(found)

    before = await context(api, lina, room_id)
    async with AsyncSession(engine) as db:  # withdrawing AI consent changes nothing: no AI tag is in it
        await db.execute(
            update(ConsentRecord)
            .where(ConsentRecord.user_id == uid(lina), ConsentRecord.kind == ConsentKind.AI_PROFILE)
            .values(revoked_at=utcnow())
        )
        await db.commit()
    assert await context(api, lina, room_id) == before


async def test_a_removed_interest_leaves_the_context_for_both_on_the_next_read(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, room_id = await partner_room(
        api, sessions, redis, test_settings, ["food", "music"], ["food", "music"]
    )
    assert (await context(api, omar, room_id))["shared_interests"] == ["food", "music"]
    changed = await api.put("/v1/me/preferences", json=preferences(["food"]), headers=bearer(lina))
    assert changed.status_code == 200, changed.text
    for who in (lina, omar):
        found = await context(api, who, room_id)
        assert found["shared_interests"] == ["food"]
        assert {"kind": "interest", "value": "music"} not in found["facts"]


async def test_a_circle_shares_only_its_language_and_the_interests_everyone_chose(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    people, room_id = await circle(
        api, engine, sessions, redis, test_settings, [["food", "music"], ["food", "music", "books"], ["food"]]
    )
    found = await context(api, people[0], room_id)
    assert (found["kind"], found["language_code"]) == ("circle", "ar")
    assert ids(found) == {str(uid(who)) for who in people}
    assert found["shared_interests"] == ["food"]
    assert found["facts"] == [{"kind": "same_language", "value": None}, {"kind": "interest", "value": "food"}]


# --- who counts -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("change", ["restricted", "blocks", "blocked_by", "deleted"])
async def test_a_member_the_viewer_may_not_see_is_left_out_with_their_interests(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    change: str,
) -> None:
    (first, second, third), room_id = await circle(
        api, engine, sessions, redis, test_settings, [["food", "music"], ["food", "music"], ["food"]]
    )
    assert (await context(api, first, room_id))["shared_interests"] == ["food"]
    async with AsyncSession(engine) as db:
        if change == "restricted":
            user = await db.get(User, uid(third))
            assert user is not None
            await safety.restrict(
                db, user, reason=ReportCategory.HARASSMENT, message=None, ends_at=None, staff_id=None
            )
        elif change == "deleted":
            await service.on_deletion(db, uid(third))
        else:  # a block between the viewer and a member that is still in the room (defence in depth)
            blocker, blocked = (first, third) if change == "blocks" else (third, first)
            db.add(Block(blocker_id=uid(blocker), blocked_id=uid(blocked)))
        await db.commit()
    found = await context(api, first, room_id)
    assert ids(found) == {str(uid(first)), str(uid(second))}
    assert found["shared_interests"] == ["food", "music"]
    assert {"kind": "interest", "value": "music"} in found["facts"]


async def test_joining_and_leaving_recompute_the_interests_and_the_room_id_never_changes(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    (first, second, third), room_id = await circle(
        api, engine, sessions, redis, test_settings, [["food", "music"], ["food", "music"], ["food"]]
    )
    assert (await context(api, first, room_id))["shared_interests"] == ["food"]
    muted = await api.put(f"/v1/rooms/{room_id}/mute", json={"muted": True}, headers=bearer(first))
    assert muted.status_code == 204
    assert (await context(api, first, room_id))["room_id"] == str(room_id)

    assert (await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(third))).status_code == 204
    after_leave = await context(api, first, room_id)
    assert after_leave["room_id"] == str(room_id)
    assert after_leave["shared_interests"] == ["food", "music"]

    newcomer = await matchable(api, learns="ar", speaks=("en",), interests=["music"])
    assert (await api.post("/v1/me/matching/circle/start", headers=bearer(newcomer))).status_code == 200
    async with sessions() as db:
        seat = await circles.invite(db, redis, test_settings, room_id, uid(newcomer))
        assert seat is not None
        await db.commit()
    assert (await say(api, newcomer, seat.id)).json()["room_id"] == str(room_id)
    refilled = await context(api, first, room_id)
    assert refilled["room_id"] == str(room_id)
    assert ids(refilled) == {str(uid(who)) for who in (first, second, newcomer)}
    assert refilled["shared_interests"] == ["music"]
    assert (await context(api, newcomer, room_id))["shared_interests"] == ["music"]


# --- access and cost --------------------------------------------------------------------------------------
async def test_only_current_members_get_the_context(
    api: AsyncClient, sessions: async_sessionmaker[AsyncSession], redis: Redis, test_settings: Settings
) -> None:
    lina, omar, room_id = await partner_room(api, sessions, redis, test_settings, ["food"], ["food"])
    outsider = await matchable(api)
    async with sessions() as db:
        assert (await rooms.shared_context(db, uid(lina), room_id)).room_id == room_id
        with pytest.raises(AppError) as refused:
            await rooms.shared_context(db, uid(outsider), room_id)
        assert refused.value.status_code == 404
    assert (await api.post(f"/v1/rooms/{room_id}/leave", headers=bearer(omar))).status_code == 204
    async with sessions() as db:
        for former in (lina, omar):
            with pytest.raises(AppError) as gone:
                await rooms.shared_context(db, uid(former), room_id)
            assert gone.value.status_code == 404


@contextmanager
def counting(engine: AsyncEngine) -> Iterator[list[str]]:
    statements: list[str] = []

    def count(*args: Any) -> None:
        statements.append(args[2])

    event.listen(engine.sync_engine, "before_cursor_execute", count)
    try:
        yield statements
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", count)


async def test_the_contexts_of_many_rooms_take_the_same_queries_as_one(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, _, partner_id = await partner_room(api, sessions, redis, test_settings, ["food"], ["food"])
    _, circle_id = await circle(api, engine, sessions, redis, test_settings, [["food"], ["food"], ["food"]])
    async with sessions() as db:
        found = list(await db.scalars(select(Room).where(Room.id.in_((partner_id, circle_id)))))
        one, both = [room for room in found if room.id == partner_id], found
        with counting(engine) as single:
            assert set(await shared_contexts(db, uid(lina), one)) == {partner_id}
        with counting(engine) as many:
            assert set(await shared_contexts(db, uid(lina), both)) == {partner_id, circle_id}
    assert len(single) == len(many)


async def restrict(engine: AsyncEngine, who: Person) -> None:
    async with AsyncSession(engine) as db:
        user = await db.get(User, uid(who))
        assert user is not None
        await safety.restrict(
            db, user, reason=ReportCategory.HARASSMENT, message=None, ends_at=None, staff_id=None
        )
        await db.commit()


@pytest.mark.parametrize("change", ["restricted", "blocks", "blocked_by"])
async def test_a_hidden_partner_leaves_only_the_viewer_and_no_facts(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    change: str,
) -> None:
    lina, omar, room_id = await partner_room(api, sessions, redis, test_settings, ["food"], ["food"])
    if change == "restricted":
        await restrict(engine, omar)
    else:  # a block row while both are still members (the real block closes the room; defence in depth)
        async with AsyncSession(engine) as db:
            blocker, blocked = (lina, omar) if change == "blocks" else (omar, lina)
            db.add(Block(blocker_id=uid(blocker), blocked_id=uid(blocked)))
            await db.commit()
    found = await context(api, lina, room_id)
    assert ids(found) == {str(uid(lina))}
    assert (found["shared_interests"], found["facts"]) == ([], [])


async def test_a_circle_with_one_member_left_to_see_shares_nothing(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    (first, second, third), room_id = await circle(
        api, engine, sessions, redis, test_settings, [["food", "music"], ["food", "music"], ["food", "music"]]
    )
    await restrict(engine, second)
    await restrict(engine, third)
    found = await context(api, first, room_id)
    assert ids(found) == {str(uid(first))}
    assert (found["shared_interests"], found["facts"]) == ([], [])  # never one person's own interests


async def test_a_member_without_an_active_learning_language_has_no_level_and_no_language_facts(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, room_id = await partner_room(api, sessions, redis, test_settings, ["food"], ["food"])
    async with AsyncSession(engine) as db:
        await db.execute(
            update(UserLanguage).where(UserLanguage.user_id == uid(omar)).values(is_active=False)
        )
        await db.commit()
    found = await context(api, lina, room_id)
    learning = {member["user_id"]: member["learning"] for member in found["members"]}
    assert learning[str(uid(omar))] is None
    assert found["shared_interests"] == ["food"]
    assert found["facts"] == []  # no language to compare, so no partner facts at all


async def test_the_room_list_gives_each_room_its_own_context(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    lina, omar, partner_id = await partner_room(
        api, sessions, redis, test_settings, ["food", "music"], ["food", "music"]
    )
    assert (await api.post("/v1/me/matching/circle/start", headers=bearer(lina))).status_code == 200
    others = []
    for chosen in (["food"], ["food", "music"]):
        who = await matchable(api, learns="ar", speaks=("en",), interests=chosen)
        assert (await api.post("/v1/me/matching/circle/start", headers=bearer(who))).status_code == 200
        others.append(who)
    await only_these_wait(sessions, lina, *others)
    assert await circles.run(sessions, redis, test_settings) == 1
    introduction_id = await circle_of(engine, lina)
    assert introduction_id is not None
    for who in (lina, *others):
        assert (await say(api, who, introduction_id)).status_code == 200
    circle_id = uuid.UUID((await state(api, lina, "circle"))["room"]["id"])

    listed = {
        item["id"]: item["context"] for item in (await api.get("/v1/rooms", headers=bearer(lina))).json()
    }
    partner, group = listed[str(partner_id)], listed[str(circle_id)]
    assert (partner["room_id"], partner["kind"]) == (str(partner_id), "partner")
    assert ids(partner) == {str(uid(lina)), str(uid(omar))}
    assert partner["shared_interests"] == ["food", "music"]
    assert partner["facts"][0] == {"kind": "each_others_language", "value": None}
    assert (group["room_id"], group["kind"]) == (str(circle_id), "circle")
    assert ids(group) == {str(uid(who)) for who in (lina, *others)}
    assert group["shared_interests"] == ["food"]
    assert group["facts"] == [{"kind": "same_language", "value": None}, {"kind": "interest", "value": "food"}]
