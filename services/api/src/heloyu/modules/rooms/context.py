"""A room's shared context (CIR-09): the one place later features get what a room's members share.

Phase 5 messages and Phase 6 Spark cards ("You both like travel and nature...") ask for this context and
never query profiles themselves. It is computed from PostgreSQL on every read, behind the room's own
membership check, and never stored or cached, so a block, a departure, a restriction or an edited
interest takes effect on the very next read.

Purpose-limited by construction: the queries below read only languages, interests, ways of practice and
usual free times, and the response is an explicit allowlist (`RoomContextOut`, extra fields forbidden).
Answers to the questions, "not sure" states, AI tags, scores, gender, country, university, time zone and
learning goals are never read here, so they can't leak. A member counts only while the viewer may see
them: an active account, and no block either way with the viewer. Interests have no visibility tier; one
appears only when every counted member chose it.

Batched: the same handful of queries for any number of rooms (the room list asks for all at once).
"""

import uuid
from collections import defaultdict
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.introductions.schemas import FactOut
from heloyu.modules.languages.models import Language
from heloyu.modules.matching.engine.explain import group_facts, shared_facts
from heloyu.modules.matching.engine.person import Lang, Person
from heloyu.modules.profiles.models import Interest, Preferences, UserInterest, UserLanguage
from heloyu.modules.rooms.models import Room, RoomMember
from heloyu.modules.rooms.schemas import ContextMemberOut, LearningOut, RoomContextOut
from heloyu.modules.safety.policies import blocked_either_way


async def shared_contexts(
    session: AsyncSession, viewer_id: uuid.UUID, rooms: Sequence[Room]
) -> dict[uuid.UUID, RoomContextOut]:
    """The context of each room, as `viewer_id` may see it. The caller has checked membership."""
    if not rooms:
        return {}
    room_ids = [room.id for room in rooms]
    members: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for room_id, user_id in await session.execute(
        select(RoomMember.room_id, RoomMember.user_id)
        .where(RoomMember.room_id.in_(room_ids), RoomMember.left_at.is_(None))
        .order_by(RoomMember.joined_at, RoomMember.user_id)
    ):
        members[room_id].append(user_id)
    everyone = {user_id for ids in members.values() for user_id in ids}
    active = set(
        await session.scalars(
            select(User.id).where(User.id.in_(everyone), User.status == AccountStatus.ACTIVE)
        )
    )
    blocked = await blocked_either_way(session, viewer_id)
    counted = {
        user_id
        for user_id in everyone
        if user_id == viewer_id or (user_id in active and user_id not in blocked)
    }

    targets: dict[uuid.UUID, tuple[Lang, str, str | None]] = {}
    spoken: dict[uuid.UUID, set[Lang]] = defaultdict(set)
    for user_id, role, is_active, level, language_id, parent_id, code in await session.execute(
        select(
            UserLanguage.user_id,
            UserLanguage.role,
            UserLanguage.is_active,
            UserLanguage.level,
            Language.id,
            Language.parent_id,
            Language.code,
        )
        .join(Language, Language.id == UserLanguage.language_id)
        .where(UserLanguage.user_id.in_(counted))
    ):
        if role == "spoken":
            spoken[user_id].add(Lang(language_id, parent_id, level))
        elif is_active:
            targets[user_id] = (Lang(language_id, parent_id), code, level)
    practice = {
        user_id: (modes, usually_free)
        for user_id, modes, usually_free in await session.execute(
            select(Preferences.user_id, Preferences.modes, Preferences.usually_free).where(
                Preferences.user_id.in_(counted)
            )
        )
    }
    interests: dict[uuid.UUID, set[str]] = defaultdict(set)
    for user_id, code in await session.execute(
        select(UserInterest.user_id, Interest.code)
        .join(Interest, Interest.id == UserInterest.interest_id)
        .where(UserInterest.user_id.in_(counted))
    ):
        interests[user_id].add(code)
    codes = dict(
        (
            await session.execute(
                select(Language.id, Language.code).where(
                    Language.id.in_(
                        {
                            item
                            for room in rooms
                            for item in (room.language_id, room.second_language_id)
                            if item
                        }
                    )
                )
            )
        ).all()
    )

    def person(user_id: uuid.UUID) -> Person | None:
        if user_id not in targets:
            return None
        target, _, level = targets[user_id]
        modes, usually_free = practice.get(user_id, ((), ()))
        return Person(
            id=user_id,
            target=target,
            target_level=level or "unknown",
            target_open=True,
            spoken=frozenset(spoken[user_id]),
            modes=frozenset(modes),
            formats=frozenset(),
            free_formats=frozenset(),
            usually_free=frozenset(usually_free),
            interests=frozenset(interests[user_id]),
        )

    contexts: dict[uuid.UUID, RoomContextOut] = {}
    for room in rooms:
        shown = [user_id for user_id in members[room.id] if user_id in counted]
        sets = [frozenset(interests[user_id]) for user_id in shown]
        shared = sorted(frozenset.intersection(*sets)) if sets else []
        facts: list[FactOut] = []
        if room.kind == "partner":
            others = [user_id for user_id in shown if user_id != viewer_id]
            me, other = person(viewer_id), person(others[0]) if len(others) == 1 else None
            if me is not None and other is not None:
                facts = [FactOut(kind=fact.kind, value=fact.value) for fact in shared_facts(me, other)]
        elif len(shown) > 1:
            facts = [
                FactOut(
                    kind="exchange"
                    if room.second_language_id and fact.kind == "same_language"
                    else fact.kind,
                    value=fact.value,
                )
                for fact in group_facts(sets)
            ]
        contexts[room.id] = RoomContextOut(
            room_id=room.id,
            kind=room.kind,
            language_code=codes[room.language_id],
            circle_kind=room.circle_kind,
            second_language_code=codes.get(room.second_language_id) if room.second_language_id else None,
            members=[
                ContextMemberOut(
                    user_id=user_id,
                    learning=(
                        LearningOut(code=targets[user_id][1], level=targets[user_id][2])
                        if user_id in targets
                        else None
                    ),
                )
                for user_id in shown
            ],
            shared_interests=shared if len(shown) > 1 else [],
            facts=facts,
        )
    return contexts
