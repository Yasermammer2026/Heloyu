"""Local test people (brief 4.8): about twelve fictional people so one person can try Heloyu alone.

`make test-people EMAIL=` adds them to the local development app for that one account; running it again
adds nobody twice. They go through the real matching rules: the engine lets a test person meet only the
account they were made for (`engine/filters.py`), and only while the environment is development or test
(checked again at every search, here in `owners_of`). Within moments of an introduction most say hello,
one says "Not now" and one never answers. They write no messages (Phase 5).

`make test-people-remove` shows what it will remove, then removes only these people and the
introductions and rooms that exist because of them. A circle or room that includes any other real
account is kept (only the test people leave it). Both commands refuse anything but the local
development database.
"""

import logging
import uuid
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import date, timedelta

from redis.asyncio import Redis
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import AppError
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import AccountStatus, ConsentKind, User
from heloyu.modules.accounts.service import grant
from heloyu.modules.introductions import service as introductions
from heloyu.modules.introductions.models import Introduction
from heloyu.modules.introductions.models import IntroductionParticipant as Participant
from heloyu.modules.languages.levels import LEVELS
from heloyu.modules.matching import cache
from heloyu.modules.matching import service as matching
from heloyu.modules.profiles.models import Interest, Preferences, Profile, UserInterest, UserLanguage
from heloyu.modules.questions.catalogue import QUESTIONS
from heloyu.modules.questions.models import ProfileAnswer
from heloyu.modules.questions.service import NOTICE
from heloyu.modules.rooms.models import Room, RoomMember
from heloyu.modules.test_people.models import TestPerson

logger = logging.getLogger(__name__)

MATCHABLE_IN = frozenset({"development", "test"})  # never production, whatever rows exist
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "postgres"})  # "postgres": the compose service


class RefusedError(Exception):
    """The command may not run here."""


@dataclass(frozen=True)
class Spec:
    name: str
    side: str  # "partner": learns what the owner speaks; "circle": learns what the owner learns
    gender: str
    level_step: int  # partner: an absolute CEFR index; circle: steps from the owner's level
    timezone: str
    behaviour: str
    comfortable_with: str = "anyone"
    hello: str | None = None


SPECS: tuple[Spec, ...] = (
    Spec("Maya", "partner", "woman", 3, "Europe/Dublin", "yes", hello="I love long walks and street food."),
    Spec("كريم", "partner", "man", 4, "Africa/Cairo", "yes", hello="أحب كرة القدم والقهوة الصباحية."),
    Spec("Leila", "partner", "woman", 5, "Asia/Dubai", "yes", "women", "Books, tea and slow mornings."),
    Spec("سامي", "partner", "man", 2, "Asia/Amman", "not_now", hello="أتعلّم ببطء لكن كل يوم."),
    Spec("Nour", "partner", "prefer_not", 4, "America/New_York", "silent"),
    Spec("هدى", "partner", "woman", 6, "Europe/London", "yes", hello="أحب الطبخ وتجربة وصفات جديدة."),
    Spec("Yusuf", "partner", "man", 3, "Asia/Riyadh", "yes", hello="Night owl. Happy to help with grammar."),
    Spec("Inès", "circle", "woman", 0, "Europe/Paris", "yes", hello="Cinema and cooking, in any order."),
    Spec("طارق", "circle", "man", 1, "Asia/Beirut", "yes", hello="أحب الموسيقى والسفر."),
    Spec("Rana", "circle", "woman", 2, "Africa/Casablanca", "yes", hello="Teacher by day, reader by night."),
    Spec("Adam", "circle", "man", -1, "Europe/Berlin", "silent"),
    Spec("سلمى", "circle", "woman", 1, "Asia/Qatar", "yes", hello="أحب الرسم والمشي على البحر."),
)


def refuse_unless_local_development(settings: Settings) -> None:
    """Both commands run only against the local development database."""
    if settings.environment != "development":
        raise RefusedError(
            f"Refusing: test people are for the local development app only (here: {settings.environment})."
        )
    host = make_url(str(settings.database_url)).host
    if host not in LOCAL_HOSTS:
        raise RefusedError(f"Refusing: the database at {host!r} is not the local development database.")


async def owners_of(session: AsyncSession, ids: Collection[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
    """For matching: each test person's one owner. Nothing outside development and test, so in
    production a fictional person meets nobody even if the rows exist."""
    if not ids or get_settings().environment not in MATCHABLE_IN:
        return {}
    rows = await session.execute(
        select(TestPerson.user_id, TestPerson.owner_id).where(
            TestPerson.user_id.in_(ids), TestPerson.owner_id.is_not(None)
        )
    )
    return {user_id: owner_id for user_id, owner_id in rows.all() if owner_id is not None}


matching.TEST_OWNERS.append(owners_of)


# --- adding -------------------------------------------------------------------------------------------
async def _owner_languages(session: AsyncSession, owner: User) -> tuple[UserLanguage, uuid.UUID]:
    target = await session.scalar(
        select(UserLanguage).where(UserLanguage.user_id == owner.id, UserLanguage.is_active)
    )
    spoken = await session.scalar(
        select(UserLanguage.language_id)
        .where(UserLanguage.user_id == owner.id, UserLanguage.role == "spoken")
        .order_by(UserLanguage.position)
        .limit(1)
    )
    if target is None or spoken is None:
        raise RefusedError("That account hasn't finished setting up (a language to learn and one spoken).")
    return target, spoken


def _level(spec: Spec, owner_level: str | None) -> str:
    cefr = LEVELS[2:]  # a1 .. c2
    if spec.side == "partner":
        return cefr[min(max(spec.level_step - 2, 0), len(cefr) - 1)]
    base = cefr.index(owner_level) if owner_level in cefr else 2  # unknown or beginner: around a2/b1
    return cefr[min(max(base + spec.level_step, 0), len(cefr) - 1)]


async def add(session: AsyncSession, redis: Redis, owner: User) -> list[str]:
    """Adds whoever of SPECS this owner doesn't have yet, each asking to be introduced. Returns the names
    added (none on a second run)."""
    if owner.is_fictional or owner.status != AccountStatus.ACTIVE:
        raise RefusedError("Test people are made for an active, real account.")
    target, spoken = await _owner_languages(session, owner)
    owner_preferences = await session.get(Preferences, owner.id)
    owner_profile = await session.get(Profile, owner.id)
    if owner_preferences is None:  # pragma: no cover - an active account finished onboarding
        raise RefusedError("That account hasn't finished onboarding.")
    have = set(
        await session.scalars(
            select(Profile.display_name)
            .join(TestPerson, TestPerson.user_id == Profile.user_id)
            .where(TestPerson.owner_id == owner.id)
        )
    )
    interests = list(
        await session.scalars(
            select(Interest.id).where(Interest.listed).order_by(Interest.sort_order).limit(8)
        )
    )
    owner_interests = list(
        await session.scalars(select(UserInterest.interest_id).where(UserInterest.user_id == owner.id))
    )
    added: list[str] = []
    for index, spec in enumerate(SPECS):
        if spec.name in have:
            continue
        person = User(
            id=uuid.uuid4(),
            auth_subject=uuid.uuid4(),  # no auth account exists for it: it can never sign in
            status=AccountStatus.ACTIVE,
            date_of_birth=date(1990 + index, 1 + index % 12, 1 + index),
            onboarded_at=utcnow(),
            is_fictional=True,
        )
        session.add(person)
        await session.flush()
        session.add(
            Profile(
                user_id=person.id,
                display_name=spec.name,
                gender=spec.gender,
                hello=spec.hello,
                home_country=owner_profile.home_country if owner_profile else None,
            )
        )
        learns, speaks = (
            (spoken, target.language_id)
            if spec.side == "partner" or spec.name in ("طارق", "Rana")
            else (target.language_id, spoken)
        )
        session.add_all(
            [
                UserLanguage(
                    user_id=person.id,
                    language_id=learns,
                    role="target",
                    level=_level(spec, target.level),
                    is_active=True,
                ),
                UserLanguage(user_id=person.id, language_id=speaks, role="spoken", level="native"),
            ]
        )
        mine = {*owner_interests[:1], *interests[index % max(len(interests), 1) :][:2]}
        session.add_all(UserInterest(user_id=person.id, interest_id=interest) for interest in mine)
        session.add(
            Preferences(
                user_id=person.id,
                modes=list(owner_preferences.modes),
                formats=[spec.side],
                usually_free=sorted({*owner_preferences.usually_free, "weekends"}),
                comfortable_with=spec.comfortable_with,
                scope="world",
                timezone=spec.timezone,
                frequency="weekly",
            )
        )
        grant(session, person.id, ConsentKind.AI_PROFILE, "test", NOTICE)
        for question in QUESTIONS:  # every question "Not sure yet": ready, and nothing invented about them
            if question.code != "frequency":
                if question.code == "motivation":
                    session.add(
                        ProfileAnswer(
                            user_id=person.id,
                            question="motivation",
                            state="answered",
                            choices=["love"],
                            body="Music",
                            language="en",
                        )
                    )
                else:
                    session.add(ProfileAnswer(user_id=person.id, question=question.code, state="not_sure"))
        session.add(ProfileAnswer(user_id=person.id, question="frequency", state="answered"))
        session.add(TestPerson(user_id=person.id, owner_id=owner.id, behaviour=spec.behaviour))
        await session.flush()
        await introductions.start(session, redis, person.id, spec.side)
        added.append(spec.name)
    await session.flush()
    return added


# --- answering ------------------------------------------------------------------------------------------
async def answer_for_test_people(
    sessions: async_sessionmaker[AsyncSession], redis: Redis, settings: Settings, now_delay: float = 0
) -> int:
    """Test people answer their open introductions as scripted: "yes" says hello, "not_now" says Not
    now, "silent" never answers. Nothing outside development and test."""
    if settings.environment not in MATCHABLE_IN:
        return 0
    async with sessions() as session:
        due = list(
            await session.execute(
                select(Participant.introduction_id, Participant.user_id, TestPerson.behaviour)
                .join(TestPerson, TestPerson.user_id == Participant.user_id)
                .join(Introduction, Introduction.id == Participant.introduction_id)
                .where(
                    Introduction.state == "offered",
                    Participant.open,
                    Participant.response == "pending",
                    TestPerson.behaviour.in_(("yes", "not_now")),
                    # Zero means immediate even if the host clock moved back after the offer.
                    *(
                        (Introduction.created_at <= utcnow() - timedelta(seconds=now_delay),)
                        if now_delay
                        else ()
                    ),
                )
                .order_by(Introduction.created_at)
            )
        )
        from sqlalchemy.orm import aliased

        from heloyu.modules.rooms.breaks import set_break

        human = aliased(RoomMember)
        returns = list(
            await session.execute(
                select(RoomMember.room_id, RoomMember.user_id)
                .join(TestPerson, TestPerson.user_id == RoomMember.user_id)
                .join(human, (human.room_id == RoomMember.room_id) & (human.user_id != RoomMember.user_id))
                .where(
                    human.ready_at.is_not(None),
                    human.left_at.is_(None),
                    RoomMember.left_at.is_(None),
                    *((human.ready_at <= utcnow() - timedelta(seconds=now_delay),) if now_delay else ()),
                )
            )
        )
    answered = 0
    for room_id, person in returns:
        async with sessions() as session:
            try:
                await set_break(session, redis, settings, person, room_id, False)
                await session.commit()
                answered += 1
            except AppError:
                await session.rollback()
    for introduction_id, user_id, behaviour in due:
        async with sessions() as session:
            try:
                await introductions.respond(
                    session, redis, settings, user_id, introduction_id, accept=behaviour == "yes"
                )
                await session.commit()
                answered += 1
            except AppError:  # it ended meanwhile (expired, cancelled, the last seat taken)
                await session.rollback()
    return answered


# --- removing --------------------------------------------------------------------------------------------
@dataclass
class Removal:
    people: list[tuple[uuid.UUID, str | None]] = field(default_factory=list)
    introductions: list[uuid.UUID] = field(default_factory=list)
    rooms: list[uuid.UUID] = field(default_factory=list)
    rooms_kept: list[uuid.UUID] = field(default_factory=list)

    def describe(self) -> str:
        lines = [f"{len(self.people)} test people: " + ", ".join(name or "?" for _, name in self.people)]
        lines.append(f"{len(self.introductions)} introductions that exist only because of them")
        lines.append(f"{len(self.rooms)} rooms that exist only because of them")
        if self.rooms_kept:
            lines.append(
                f"{len(self.rooms_kept)} rooms kept because another real person is in them "
                "(only the test people leave)"
            )
        return "\n".join(lines)


async def plan_removal(session: AsyncSession) -> Removal:
    """What `remove` would remove. Nothing is changed."""
    owners = dict((await session.execute(select(TestPerson.user_id, TestPerson.owner_id))).all())
    tests = set(owners)
    if not tests:
        return Removal()
    names = dict(
        (
            await session.execute(
                select(Profile.user_id, Profile.display_name).where(Profile.user_id.in_(tests))
            )
        ).all()
    )
    removal = Removal(
        people=sorted(((user_id, names.get(user_id)) for user_id in tests), key=lambda p: str(p[1]))
    )

    def only_because_of_them(people: set[uuid.UUID]) -> bool:
        involved = people & tests
        real = people - tests
        return bool(involved) and real <= {owners[user_id] for user_id in involved}

    by_introduction: dict[uuid.UUID, set[uuid.UUID]] = {}
    for introduction_id, user_id in await session.execute(
        select(Participant.introduction_id, Participant.user_id).where(
            Participant.introduction_id.in_(
                select(Participant.introduction_id).where(Participant.user_id.in_(tests))
            )
        )
    ):
        by_introduction.setdefault(introduction_id, set()).add(user_id)
    removal.introductions = sorted(i for i, people in by_introduction.items() if only_because_of_them(people))

    by_room: dict[uuid.UUID, set[uuid.UUID]] = {}
    for room_id, user_id in await session.execute(
        select(RoomMember.room_id, RoomMember.user_id).where(
            RoomMember.room_id.in_(select(RoomMember.room_id).where(RoomMember.user_id.in_(tests)))
        )
    ):
        by_room.setdefault(room_id, set()).add(user_id)
    for room_id, people in sorted(by_room.items()):
        (removal.rooms if only_because_of_them(people) else removal.rooms_kept).append(room_id)
    return removal


async def remove(session: AsyncSession, redis: Redis, removal: Removal) -> None:
    """Removes exactly what `plan_removal` listed. Owners' own accounts and answers are untouched; in a
    room that is kept, the test people's seats simply go with them."""
    test_ids = [user_id for user_id, _ in removal.people]
    owners = {
        owner
        for owner in await session.scalars(
            select(TestPerson.owner_id).where(TestPerson.user_id.in_(test_ids))
        )
        if owner is not None
    }
    if removal.rooms:
        await session.execute(delete(Room).where(Room.id.in_(removal.rooms)))
    if removal.introductions:
        await session.execute(delete(Introduction).where(Introduction.id.in_(removal.introductions)))
    if test_ids:
        await session.execute(delete(User).where(User.id.in_(test_ids), User.is_fictional))
    await session.flush()
    await cache.forget(redis, *owners)
