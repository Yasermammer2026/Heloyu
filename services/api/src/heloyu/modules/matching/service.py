"""Matching against PostgreSQL: load `Person` values in bulk, find candidates, recheck a pair.

PostgreSQL is the authority (MAT-14). The engine never touches the database; this module never decides
anything the engine decides. Only stored, permitted features are read: no messages, no chats, and no
call to any AI provider (MAT-05, MAT-13). AI suggestions count only while their consent stands.
"""

import dataclasses
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable, Collection
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.config import Settings, get_settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import ConsentKind, ConsentRecord, User
from heloyu.modules.enrichment.models import ProfileEnrichment
from heloyu.modules.enrichment.service import effective
from heloyu.modules.languages.models import Language, MatchingStatus
from heloyu.modules.matching.engine.filters import why_not
from heloyu.modules.matching.engine.person import Lang, Person
from heloyu.modules.profiles.models import (
    Interest,
    Preferences,
    Profile,
    UserInterest,
    UserLanguage,
    UserSettings,
)
from heloyu.modules.questions.models import ProfileAnswer
from heloyu.modules.questions.service import NOTICE, ready_many
from heloyu.modules.safety.models import Block
from heloyu.modules.universities.models import University, UniversityMembership, UniversityStatus

CANDIDATE_LIMIT = 2000  # people loaded per search; ranking keeps the best 50

# Later slices add exclusions (cooldowns, ended partnerships) and capacity (active partners, circles)
# without this module knowing about them: each returns, per person, what to add.
Exclusions = Callable[
    [AsyncSession, Collection[uuid.UUID], datetime], Awaitable[dict[uuid.UUID, set[uuid.UUID]]]
]
# Settings: the caller's, so an offer and a final yes count places with the settings they were given.
Capacity = Callable[
    [AsyncSession, Collection[uuid.UUID], Settings | None], Awaitable[dict[uuid.UUID, set[str]]]
]
Waiting = Callable[[AsyncSession, Collection[uuid.UUID]], Awaitable[dict[uuid.UUID, datetime]]]
# Who may be searched at all, by name ("waiting": people who asked to be introduced, from 4.4). The
# pool is applied in SQL before the candidate limit, so a large population never hides anyone waiting.
Pool = Callable[[str], Select[uuid.UUID]]
# Local test people (4.8): who each may meet. The registered source returns nothing in production.
TestOwners = Callable[[AsyncSession, Collection[uuid.UUID]], Awaitable[dict[uuid.UUID, uuid.UUID]]]
POOLS: dict[str, Pool] = {}
TEST_OWNERS: list[TestOwners] = []
EXCLUSIONS: list[Exclusions] = []
FULL_FORMATS: list[Capacity] = []  # formats a person has no room for
WAITING: list[Waiting] = []


def _family() -> ColumnElement[uuid.UUID]:
    return func.coalesce(Language.parent_id, Language.id)


async def _blocks(session: AsyncSession, ids: Collection[uuid.UUID]) -> dict[uuid.UUID, set[uuid.UUID]]:
    found: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    rows = await session.execute(
        select(Block.blocker_id, Block.blocked_id).where(
            or_(Block.blocker_id.in_(ids), Block.blocked_id.in_(ids))
        )
    )
    for blocker, blocked in rows.all():
        found[blocker].add(blocked)
        found[blocked].add(blocker)
    return found


async def load_people(
    session: AsyncSession,
    ids: Collection[uuid.UUID],
    now: datetime | None = None,
    settings: Settings | None = None,
    *,
    wait_for_tags: bool = True,
) -> dict[uuid.UUID, Person]:
    """Everyone in `ids` who has a learning language and practice preferences, as engine values."""
    now = now or utcnow()
    ids = list(dict.fromkeys(ids))
    if not ids:
        return {}
    ready = await ready_many(session, ids)

    targets: dict[uuid.UUID, tuple[Lang, str, bool]] = {}
    spoken: dict[uuid.UUID, set[Lang]] = defaultdict(set)
    rows = await session.execute(
        select(
            UserLanguage.user_id,
            UserLanguage.role,
            UserLanguage.is_active,
            UserLanguage.level,
            Language.id,
            Language.parent_id,
            Language.matching_status,
        )
        .join(Language, Language.id == UserLanguage.language_id)
        .where(UserLanguage.user_id.in_(ids))
    )
    for user_id, role, active, level, language_id, parent_id, status in rows.all():
        lang = Lang(language_id, parent_id)
        if role == "spoken":
            spoken[user_id].add(Lang(language_id, parent_id, level))
        elif active:
            targets[user_id] = (lang, level or "unknown", status == MatchingStatus.OPEN)

    preferences = {
        row.user_id: row
        for row in await session.scalars(select(Preferences).where(Preferences.user_id.in_(ids)))
    }
    profiles = {
        row.user_id: row for row in await session.scalars(select(Profile).where(Profile.user_id.in_(ids)))
    }
    paused = set(
        await session.scalars(
            select(UserSettings.user_id).where(UserSettings.user_id.in_(ids), UserSettings.matching_paused)
        )
    )
    interests: dict[uuid.UUID, set[str]] = defaultdict(set)
    for user_id, code in await session.execute(
        select(UserInterest.user_id, Interest.code)
        .join(Interest, Interest.id == UserInterest.interest_id)
        .where(UserInterest.user_id.in_(ids))
    ):
        interests[user_id].add(code)
    answers: dict[uuid.UUID, dict[str, list[str]]] = defaultdict(dict)
    for user_id, question, choices in await session.execute(
        select(ProfileAnswer.user_id, ProfileAnswer.question, ProfileAnswer.choices).where(
            ProfileAnswer.user_id.in_(ids),
            ProfileAnswer.state == "answered",
            ProfileAnswer.question.in_(("talk_style", "motivation")),
        )
    ):
        answers[user_id][question] = list(choices)
    consented = set(
        await session.scalars(
            select(ConsentRecord.user_id).where(
                ConsentRecord.user_id.in_(ids),
                ConsentRecord.kind == ConsentKind.AI_PROFILE,
                ConsentRecord.document_version == NOTICE,
                ConsentRecord.revoked_at.is_(None),
            )
        )
    )
    if wait_for_tags:
        cutoff = now - timedelta(minutes=get_settings().ai_profile_wait_minutes)
        ready.difference_update(
            await session.scalars(
                select(ProfileEnrichment.user_id).where(
                    ProfileEnrichment.user_id.in_(ready),
                    ProfileEnrichment.state != "ready",
                    ProfileEnrichment.requested_at > cutoff,
                )
            )
        )
    suggestions = {
        row.user_id: effective(row)
        for row in await session.scalars(
            select(ProfileEnrichment).where(ProfileEnrichment.user_id.in_(consented))
        )
    }
    memberships = await session.execute(
        select(UniversityMembership.user_id, UniversityMembership.university_id)
        .join(University, University.id == UniversityMembership.university_id)
        .where(
            UniversityMembership.user_id.in_(ids),
            UniversityMembership.revoked_at.is_(None),
            UniversityMembership.expires_at > now,
            University.status == UniversityStatus.ACTIVE,
        )
    )
    campus: dict[uuid.UUID, uuid.UUID] = dict(memberships.all())
    fictional = set(await session.scalars(select(User.id).where(User.id.in_(ids), User.is_fictional)))
    test_for: dict[uuid.UUID, uuid.UUID] = {}
    for owners in TEST_OWNERS:
        test_for |= await owners(session, [user_id for user_id in ids if user_id in fictional])
    excluded = await _blocks(session, ids)
    for extra in EXCLUSIONS:
        for user_id, others in (await extra(session, ids, now)).items():
            excluded[user_id] |= others
    full: dict[uuid.UUID, set[str]] = defaultdict(set)
    for capacity in FULL_FORMATS:
        for user_id, formats in (await capacity(session, ids, settings)).items():
            full[user_id] |= formats
    waiting: dict[uuid.UUID, datetime] = {}
    for source in WAITING:
        waiting |= await source(session, ids)

    from sqlalchemy.orm import aliased

    from heloyu.modules.rooms.models import RoomMember

    other = aliased(RoomMember)
    partners: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for owner, peer in await session.execute(
        select(RoomMember.user_id, other.user_id)
        .join(other, RoomMember.room_id == other.room_id)
        .where(
            RoomMember.user_id.in_(ids),
            RoomMember.kind == "partner",
            RoomMember.left_at.is_(None),
            other.left_at.is_(None),
            other.user_id != RoomMember.user_id,
        )
    ):
        partners[owner].add(peer)
    seated: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for user, room in await session.execute(
        select(RoomMember.user_id, RoomMember.room_id).where(
            RoomMember.kind == "circle", RoomMember.user_id.in_(ids), RoomMember.left_at.is_(None)
        )
    ):
        seated[user].add(room)
    people: dict[uuid.UUID, Person] = {}
    for user_id in ids:
        if user_id not in targets or user_id not in preferences:
            continue  # not far enough through onboarding to be anyone's candidate
        target, level, open_ = targets[user_id]
        prefs = preferences[user_id]
        profile = profiles.get(user_id)
        ai = suggestions.get(user_id, {})
        own = answers.get(user_id, {})
        people[user_id] = Person(
            id=user_id,
            target=target,
            target_level=level,
            target_open=open_,
            spoken=frozenset(spoken[user_id]),
            modes=frozenset(prefs.modes),
            formats=frozenset(prefs.formats),
            circles=frozenset(seated[user_id]),
            partners=frozenset(partners[user_id]),
            free_formats=frozenset(prefs.formats) - full[user_id],
            comfortable_with=prefs.comfortable_with,
            gender=profile.gender if profile else None,
            scope=prefs.scope,
            home_country=profile.home_country if profile else None,
            campus=campus.get(user_id),
            timezone=prefs.timezone,
            usually_free=frozenset(prefs.usually_free),
            frequency=prefs.frequency,
            talk_style=next(iter(own.get("talk_style", [])), None),
            interests=frozenset(interests[user_id]),
            motivations=frozenset(own.get("motivation", [])) | frozenset(ai.get("motivations", [])),
            topics=frozenset(ai.get("topics", [])),
            communication=frozenset(ai.get("communication", [])),
            partner_preferences=frozenset(ai.get("partner_preferences", [])),
            ready=user_id in ready,
            paused=user_id in paused,
            fictional=user_id in fictional,
            test_for=test_for.get(user_id),
            excluded=frozenset(excluded[user_id]),
            waiting_since=waiting.get(user_id),
        )
    return people


async def candidate_ids(
    session: AsyncSession, person: Person, format: str, pool: str = "all"
) -> list[uuid.UUID]:
    """A broad, cheap first pass in SQL by language (and pool); the engine applies every hard filter
    afterwards."""
    family = _family()
    learners = select(UserLanguage.user_id).join(Language, Language.id == UserLanguage.language_id)
    if format == "partner":
        my_families = {lang.family() for lang in person.spoken}
        learn_what_i_speak = learners.where(UserLanguage.is_active, family.in_(my_families))
        speak_what_i_learn = learners.where(UserLanguage.role == "spoken", family == person.target.family())
        found = learn_what_i_speak.intersect(speak_what_i_learn).subquery()
    else:
        targets = {person.target.id, *(lang.id for lang in person.spoken)}
        found = learners.where(UserLanguage.is_active, UserLanguage.language_id.in_(targets)).subquery()
    query = select(found.c.user_id)
    if pool != "all":
        query = query.where(found.c.user_id.in_(POOLS[pool](format)))
    rows = await session.scalars(query.order_by(found.c.user_id).limit(CANDIDATE_LIMIT + 1))
    return [user_id for user_id in rows if user_id != person.id][:CANDIDATE_LIMIT]


async def recheck(
    session: AsyncSession,
    a: uuid.UUID,
    b: uuid.UUID,
    format: str,
    now: datetime | None = None,
    *,
    capacity: bool = True,
    settings: Settings | None = None,
) -> str | None:
    """Every hard filter again, from PostgreSQL, never from a cache: before an offer, an acceptance and a
    room (MAT-08, MAT-14). Returns the reason they may not meet, or None. `capacity=False` leaves free
    capacity to the caller, which counts it itself under its locks (a partner final yes, CIR-10)."""
    people = await load_people(session, [a, b], now, settings, wait_for_tags=False)
    if a not in people or b not in people:
        return "not_ready"
    first, second = people[a], people[b]
    if not capacity:
        first = dataclasses.replace(first, free_formats=first.formats)
        second = dataclasses.replace(second, free_formats=second.formats)
    return why_not(first, second, format)
