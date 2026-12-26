"""Local test people (4.8) on the test stack: never on anyone's development data.

Acceptance (docs/phase-4-status.md, 4.8): about twelve varied fictional people for one named account;
running again adds nobody twice; they go through the real matching rules and meet only that account
(a second real account who would fit them never meets them); two of them never become partners, and
a circle of them always includes the account; within one pass most say hello, one says "Not now" and
one never answers; they are labelled as test people wherever they appear; nothing of it works in
production even if the rows exist; removal takes only them and what exists because of them, keeps
any room another real person is in, and leaves the account and its answers as they were; both
commands refuse anything but the local development database.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu import cli
from heloyu.core.config import Settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import User
from heloyu.modules.introductions import circles
from heloyu.modules.introductions import service as introductions
from heloyu.modules.introductions.models import Introduction, MatchRequest
from heloyu.modules.introductions.models import IntroductionParticipant as Participant
from heloyu.modules.matching import service as matching
from heloyu.modules.questions.models import ProfileAnswer
from heloyu.modules.rooms.models import Room, RoomMember
from heloyu.modules.test_people import service
from heloyu.modules.test_people.models import TestPerson
from tests.integration.test_introductions import state, wait
from tests.integration.test_matching import matchable, uid
from tests.support.accounts import bearer

pytestmark = [
    pytest.mark.usefixtures("retire_new_people"),
    pytest.mark.integration,
    pytest.mark.covers("introductions", "matching"),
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


@pytest.fixture(autouse=True)
async def no_other_open_circles(engine: AsyncEngine) -> None:
    async with AsyncSession(engine) as db:
        await db.execute(
            update(Room).where(Room.kind == "circle", Room.closed_at.is_(None)).values(closed_at=utcnow())
        )
        await db.commit()


async def owner_with_test_people(
    api: AsyncClient, engine: AsyncEngine, redis: Redis, **preferences: Any
) -> tuple[Person, dict[str, uuid.UUID]]:
    owner = await matchable(api, **preferences)
    async with AsyncSession(engine) as db:
        user = await db.get(User, uid(owner))
        assert user is not None
        added = await service.add(db, redis, user)
        await db.commit()
    assert len(added) == len(service.SPECS)
    return owner, await people_of(engine, owner)


async def people_of(engine: AsyncEngine, owner: Person) -> dict[str, uuid.UUID]:
    from heloyu.modules.profiles.models import Profile

    async with AsyncSession(engine) as db:
        rows = await db.execute(
            select(Profile.display_name, TestPerson.user_id)
            .join(TestPerson, TestPerson.user_id == Profile.user_id)
            .where(TestPerson.owner_id == uid(owner))
        )
        return {str(name): user_id for name, user_id in rows.all()}


async def introductions_of(engine: AsyncEngine, user_id: uuid.UUID) -> list[set[uuid.UUID]]:
    async with AsyncSession(engine) as db:
        ids = list(
            await db.scalars(select(Participant.introduction_id).where(Participant.user_id == user_id))
        )
        groups = []
        for introduction_id in ids:
            groups.append(
                set(
                    await db.scalars(
                        select(Participant.user_id).where(Participant.introduction_id == introduction_id)
                    )
                )
            )
        return groups


async def let_only_these_wait(sessions: async_sessionmaker[AsyncSession], *ids: uuid.UUID) -> None:
    async with sessions() as db:
        await db.execute(
            update(MatchRequest)
            .where(MatchRequest.user_id.not_in(list(ids)), MatchRequest.state.in_(("waiting", "paused")))
            .values(state="cancelled", paused_reason=None)
        )
        await db.commit()


# --- adding ---------------------------------------------------------------------------------------------
async def test_twelve_varied_people_are_added_once_and_start_waiting(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    owner, people = await owner_with_test_people(api, engine, redis)
    assert len(people) == 12
    async with AsyncSession(engine) as db:
        users = (await db.scalars(select(User).where(User.id.in_(people.values())))).all()
        assert all(user.is_fictional for user in users)
        requests = (
            await db.scalars(select(MatchRequest).where(MatchRequest.user_id.in_(people.values())))
        ).all()
        assert {request.state for request in requests} == {"waiting"}
        assert {request.format for request in requests} == {"partner", "circle"}
        behaviours = list(
            await db.scalars(select(TestPerson.behaviour).where(TestPerson.owner_id == uid(owner)))
        )
        user = await db.get(User, uid(owner))
        assert user is not None
        assert await service.add(db, redis, user) == []  # a second run adds nobody
    assert behaviours.count("not_now") == 1
    assert behaviours.count("silent") == 2
    assert any("\u0600" <= char <= "\u06ff" for name in people for char in name)  # EN and AR names
    assert len(await people_of(engine, owner)) == 12


async def test_people_are_made_only_for_an_active_real_account_that_finished_setting_up(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    owner, people = await owner_with_test_people(api, engine, redis)
    async with AsyncSession(engine) as db:
        fictional = await db.get(User, next(iter(people.values())))
        assert fictional is not None
        with pytest.raises(service.RefusedError):
            await service.add(db, redis, fictional)
        from heloyu.modules.profiles.models import UserLanguage

        await db.execute(
            delete(UserLanguage).where(UserLanguage.user_id == uid(owner), UserLanguage.role == "spoken")
        )
        user = await db.get(User, uid(owner))
        assert user is not None
        with pytest.raises(service.RefusedError):
            await service.add(db, redis, user)
        await db.rollback()


# --- matching ------------------------------------------------------------------------------------------
async def test_they_meet_only_their_account_and_answer_as_scripted(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    owner, people = await owner_with_test_people(api, engine, redis)
    stranger = await matchable(api)  # fits the partner-side test people exactly as the owner does
    await wait(api, stranger)
    await let_only_these_wait(sessions, uid(stranger), *people.values())
    assert await introductions.run(sessions, redis, test_settings) == 0  # nobody for the stranger,
    # and two test people are never introduced to each other
    await wait(api, owner)
    await let_only_these_wait(sessions, uid(owner), uid(stranger), *people.values())
    assert await introductions.run(sessions, redis, test_settings) == 1
    [group] = await introductions_of(engine, uid(owner))
    assert uid(stranger) not in group
    assert (group - {uid(owner)}) <= set(people.values())
    assert await introductions_of(engine, uid(stranger)) == []

    answered = await service.answer_for_test_people(sessions, redis, test_settings)
    assert answered >= 1
    offered = (await state(api, owner))["introduction"]
    seen = (await api.get(f"/v1/introductions/{offered['id']}", headers=bearer(owner))).json()
    assert seen["people"][0]["test"] is True  # labelled wherever they appear
    accepted = await api.post(f"/v1/introductions/{offered['id']}/accept", headers=bearer(owner))
    assert accepted.json()["room_id"] is not None  # the test person had said hello
    room = (await api.get(f"/v1/rooms/{accepted.json()['room_id']}", headers=bearer(owner))).json()
    assert next(member for member in room["members"] if not member["me"])["person"]["test"] is True
    path = f"/v1/rooms/{room['id']}"
    for value in (True, False):
        assert (
            await api.put(path + "/break", headers=bearer(owner), json={"on_break": value})
        ).status_code == 204
    await service.answer_for_test_people(sessions, redis, test_settings, now_delay=3600)
    assert (await api.get(path, headers=bearer(owner))).json()["ready"] is True
    await service.answer_for_test_people(sessions, redis, test_settings)
    assert (await api.get(path, headers=bearer(owner))).json()["on_break"] is False


async def test_one_says_not_now_and_one_never_answers(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    owner, people = await owner_with_test_people(api, engine, redis)
    await wait(api, owner)
    for name, response, state_ in (("سامي", "declined", "declined"), ("Nour", "pending", "offered")):
        async with sessions() as db:
            introduction = await introductions.offer(db, redis, test_settings, uid(owner), people[name])
            assert introduction is not None, name
            await db.commit()
        await service.answer_for_test_people(sessions, redis, test_settings)
        async with AsyncSession(engine) as db:
            row = await db.get(Introduction, introduction.id)
            theirs = await db.get(Participant, (introduction.id, people[name]))
            assert row is not None
            assert theirs is not None
            assert (theirs.response, row.state) == (response, state_), name
            if state_ == "offered":
                await introductions._close(db, row, "cancelled", utcnow())
                await db.commit()


async def test_a_circle_of_test_people_always_includes_their_account(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    owner, people = await owner_with_test_people(api, engine, redis)
    circle_side = [people[name] for name in ("Inès", "طارق", "Rana", "Adam", "سلمى")]
    await let_only_these_wait(sessions, *circle_side)
    assert await circles.run(sessions, redis, test_settings) == 0  # never a circle without the owner
    started = await api.post("/v1/me/matching/circle/start", headers=bearer(owner))
    assert started.status_code == 200
    await let_only_these_wait(sessions, uid(owner), *circle_side)
    assert await circles.run(sessions, redis, test_settings) == 1
    assert await service.answer_for_test_people(sessions, redis, test_settings) == 2
    offered = (await state(api, owner, "circle"))["introduction"]
    accepted = await api.post(f"/v1/introductions/{offered['id']}/accept", headers=bearer(owner))
    assert accepted.json()["circle_kind"] == "exchange"
    room_id = accepted.json()["room_id"]
    assert room_id is not None  # the circle opened with the owner and two test people
    async with AsyncSession(engine) as db:
        members = set(
            await db.scalars(select(RoomMember.user_id).where(RoomMember.room_id == uuid.UUID(room_id)))
        )
    assert uid(owner) in members
    assert len(members) == 3


async def test_nothing_of_it_works_in_production_even_if_the_rows_exist(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner, people = await owner_with_test_people(api, engine, redis)
    production = test_settings.model_copy(update={"environment": "production"})
    monkeypatch.setattr(service, "get_settings", lambda: production)
    async with AsyncSession(engine) as db:
        assert await service.owners_of(db, list(people.values())) == {}
        loaded = await matching.load_people(db, [uid(owner), *people.values()])
    assert all(loaded[user_id].test_for is None for user_id in people.values() if user_id in loaded)
    assert await service.answer_for_test_people(sessions, redis, production) == 0
    await wait(api, owner)
    await let_only_these_wait(sessions, uid(owner), *people.values())
    assert await introductions.run(sessions, redis, test_settings) == 0


# --- removing ---------------------------------------------------------------------------------------------
async def test_removal_takes_only_them_and_what_exists_because_of_them(
    monkeypatch: pytest.MonkeyPatch,
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    test_settings: Settings,
) -> None:
    async with AsyncSession(engine) as db:  # start from no test people at all in this test database
        leftover = await service.plan_removal(db)
        await service.remove(db, redis, leftover)
        await db.commit()
    owner, people = await owner_with_test_people(api, engine, redis)
    other = await matchable(api)
    async with AsyncSession(engine) as db:
        answers_before = await db.scalar(
            select(func.count()).select_from(ProfileAnswer).where(ProfileAnswer.user_id == uid(owner))
        )
        # A partner room that exists only because of a test person, and a circle with another real person.
        partner = Room(kind="partner", language_id=await _language(db, owner), capacity=2)
        shared = Room(kind="circle", language_id=partner.language_id, capacity=5)
        db.add_all([partner, shared])
        await db.flush()
        db.add_all(
            [
                RoomMember(room_id=partner.id, user_id=uid(owner), kind="partner"),
                RoomMember(room_id=partner.id, user_id=people["Maya"], kind="partner"),
                RoomMember(room_id=shared.id, user_id=uid(owner), kind="circle"),
                RoomMember(room_id=shared.id, user_id=uid(other), kind="circle"),
                RoomMember(room_id=shared.id, user_id=people["Rana"], kind="circle"),
            ]
        )
        partner_id, shared_id = partner.id, shared.id
        await db.commit()
    monkeypatch.setattr(test_settings, "partner_limit", 1)
    # The owner has a partner (no break), so asking for another is refused (CIR-10); the pass below
    # still runs with the test people waiting, as before.
    refused = await api.post("/v1/me/matching/partner/start", headers=bearer(owner))
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "partner_active"
    await let_only_these_wait(sessions, uid(owner), *people.values())
    await introductions.run(sessions, redis, test_settings)

    async with AsyncSession(engine) as db:
        plan = await service.plan_removal(db)
    assert {user_id for user_id, _ in plan.people} == set(people.values())
    assert plan.rooms == [partner_id]
    assert plan.rooms_kept == [shared_id]
    assert "12 test people" in plan.describe()
    assert "kept because another real person" in plan.describe()
    async with AsyncSession(engine) as db:
        await service.remove(db, redis, plan)
        await db.commit()
    async with AsyncSession(engine) as db:
        assert (
            await db.scalar(select(func.count()).select_from(User).where(User.id.in_(people.values()))) == 0
        )
        assert await db.get(Room, partner_id) is None
        kept = set(await db.scalars(select(RoomMember.user_id).where(RoomMember.room_id == shared_id)))
        assert kept == {uid(owner), uid(other)}
        assert await db.get(User, uid(owner)) is not None
        answers_after = await db.scalar(
            select(func.count()).select_from(ProfileAnswer).where(ProfileAnswer.user_id == uid(owner))
        )
        assert answers_after == answers_before
        assert await introductions_of(engine, uid(owner)) == []
        assert (await service.plan_removal(db)).people == []


async def _language(db: AsyncSession, who: Person) -> uuid.UUID:
    from heloyu.modules.profiles.models import UserLanguage

    found = await db.scalar(
        select(UserLanguage.language_id).where(UserLanguage.user_id == uid(who), UserLanguage.is_active)
    )
    assert found is not None
    return found


# --- refusing ----------------------------------------------------------------------------------------------
def test_both_commands_refuse_anything_but_the_local_development_database(test_settings: Settings) -> None:
    for environment in ("test", "production"):
        with pytest.raises(service.RefusedError, match="development app only"):
            service.refuse_unless_local_development(
                test_settings.model_copy(update={"environment": environment})
            )
    remote = test_settings.model_copy(
        update={
            "environment": "development",
            "database_url": "postgresql+asyncpg://u:p@db.example.com:5432/heloyu",
        }
    )
    with pytest.raises(service.RefusedError, match="not the local development database"):
        service.refuse_unless_local_development(remote)
    service.refuse_unless_local_development(test_settings.model_copy(update={"environment": "development"}))


def test_the_cli_refuses_on_the_test_stack(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["heloyu.cli", "test-people", "--email", "someone@example.test"]) == 1
    assert cli.main(["heloyu.cli", "test-people-remove", "--yes"]) == 1
    assert "development app only" in capsys.readouterr().err
