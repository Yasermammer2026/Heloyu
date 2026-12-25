"""Circles (4.5; MAT-03, MAT-15, CIR-02, CIR-04, CIR-05): three people open one together, then free seats
are offered one at a time up to five.

The same introduction model, states, lock order and endings as partners (ADR 0010), with three
differences:

- every pair is checked, at the offer and again at the final yes, and a newcomer against every member;
- while a new circle is still forming, each person sees how many said yes ("2 of 3"), never who;
- a "Not now" or a silence keeps nobody apart: a circle isn't a judgement of one person. A newcomer who
  says no to one circle isn't offered that same circle again during the cooldown.

All rules here are proposed (brief 4.5) and recorded in ADR 0011.
"""

import logging
import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql.elements import ColumnElement

from heloyu.core.config import Settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.audit.service import record
from heloyu.modules.introductions import partners, service
from heloyu.modules.introductions.models import Introduction, MatchRequest
from heloyu.modules.introductions.models import IntroductionParticipant as Participant
from heloyu.modules.languages.models import Language
from heloyu.modules.matching import cache, search
from heloyu.modules.matching import service as matching
from heloyu.modules.matching.engine.circles import form, why_not_joining, why_not_together
from heloyu.modules.matching.engine.rules import CIRCLE_CAPACITY, CIRCLE_OPENS_AT, WAIT_BONUS_DAYS
from heloyu.modules.matching.engine.rules import VERSION as RULES_VERSION
from heloyu.modules.profiles.models import Preferences, UserLanguage
from heloyu.modules.rooms.models import Room, RoomMember


async def backup_candidates(
    session: AsyncSession, ids: Sequence[uuid.UUID], settings: Settings, now: datetime
) -> set[uuid.UUID]:
    possible = (
        select(UserLanguage.user_id)
        .join(Language, Language.id == UserLanguage.language_id)
        .where(
            UserLanguage.role == "spoken",
            Language.matching_status == "open",
            UserLanguage.user_id == MatchRequest.user_id,
            UserLanguage.language_id != MatchRequest.language_id,
        )
        .exists()
    )
    already = (
        select(RoomMember.user_id)
        .join(Room, Room.id == RoomMember.room_id)
        .where(RoomMember.left_at.is_(None), Room.circle_kind == "same_language")
    )
    cooling = (
        select(Participant.user_id)
        .join(Introduction, Introduction.id == Participant.introduction_id)
        .where(
            Introduction.format == "circle",
            Introduction.state.in_(("declined", "expired")),
            Introduction.closed_at > now - timedelta(hours=settings.circle_backup_cooldown_hours),
            Participant.response.in_(("declined", "pending")),
            (Introduction.state == "expired") | (Participant.response == "declined"),
        )
    )
    return set(
        await session.scalars(
            select(MatchRequest.user_id)
            .join(Preferences, Preferences.user_id == MatchRequest.user_id)
            .where(
                MatchRequest.user_id.in_(ids),
                MatchRequest.format == "circle",
                MatchRequest.state.in_(("waiting", "paused")),
                ~Preferences.exchange_only,
                MatchRequest.user_id.not_in(cooling),
                (~possible | MatchRequest.user_id.not_in(already)),
                (MatchRequest.waiting_since <= now - timedelta(days=settings.circle_backup_days)) | ~possible,
            )
        )
    )


def languages(room: Room | Introduction) -> set[uuid.UUID]:
    return {room.language_id, room.second_language_id} if room.second_language_id else {room.language_id}


logger = logging.getLogger(__name__)


async def _waiting_requests(session: AsyncSession, ids: Sequence[uuid.UUID]) -> list[MatchRequest]:
    """Their waiting circle requests, locked in user id order (ADR 0010's lock order)."""
    return list(
        await session.scalars(
            select(MatchRequest)
            .where(
                MatchRequest.user_id.in_(ids),
                MatchRequest.format == "circle",
                MatchRequest.state == "waiting",
            )
            .order_by(MatchRequest.user_id)
            .with_for_update()
        )
    )


async def _members(session: AsyncSession, room_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        await session.scalars(
            select(RoomMember.user_id)
            .where(RoomMember.room_id == room_id, RoomMember.left_at.is_(None))
            .order_by(RoomMember.user_id)
        )
    )


async def _insert(
    session: AsyncSession,
    settings: Settings,
    ids: Sequence[uuid.UUID],
    language_id: uuid.UUID,
    now: datetime,
    second: uuid.UUID | None = None,
    room_id: uuid.UUID | None = None,
) -> Introduction | None:
    introduction = Introduction(
        format="circle",
        language_id=language_id,
        second_language_id=second,
        circle_kind="exchange" if second else "same_language",
        rules_version=RULES_VERSION,
        created_at=now,
        expires_at=now + timedelta(hours=settings.introduction_ttl_hours),
        room_id=room_id,
    )
    notify_after = {user_id: await service._quiet_until(session, user_id, now) for user_id in ids}
    try:
        async with session.begin_nested():  # every row belongs to the savepoint: a clash undoes only it
            session.add(introduction)
            await session.flush()
            for user_id in ids:
                session.add(
                    Participant(
                        introduction_id=introduction.id,
                        user_id=user_id,
                        format="circle",
                        notify_after=notify_after[user_id],
                    )
                )
            await session.flush()
    except IntegrityError:  # one of them got another circle introduction a moment ago
        return None
    record(
        session,
        "introduction.offered",
        actor_type="system",
        subject_type="introduction",
        subject_id=introduction.id,
        details={"format": "circle", "seat": room_id is not None},
    )
    return introduction


async def recent_groups(
    session: AsyncSession, ids: Sequence[uuid.UUID], settings: Settings, now: datetime
) -> frozenset[frozenset[uuid.UUID]]:
    related = select(Participant.introduction_id).where(
        Participant.user_id.in_(ids), Participant.format == "circle"
    )
    groups = await session.scalars(
        select(func.array_agg(Participant.user_id))
        .join(Introduction, Introduction.id == Participant.introduction_id)
        .where(
            Introduction.id.in_(related),
            Introduction.room_id.is_(None),
            Introduction.state.in_(("declined", "expired")),
            Introduction.closed_at > now - timedelta(days=settings.introduction_cooldown_days),
        )
        .group_by(Participant.introduction_id)
    )
    return frozenset(frozenset(g) for g in groups)


async def offer_new(
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    ids: Sequence[uuid.UUID],
    now: datetime | None = None,
) -> Introduction | None:
    """Offer a new circle to these waiting people, if every pair still fits in PostgreSQL."""
    now = now or utcnow()
    ids = sorted(set(ids))
    requests = await _waiting_requests(session, ids)
    if not CIRCLE_OPENS_AT <= len(ids) <= CIRCLE_CAPACITY or len(requests) != len(ids):
        return None
    await partners.lock_people(session, ids)
    if frozenset(ids) in await recent_groups(session, ids, settings, now):
        return None
    people = await matching.load_people(session, ids, now, settings=settings)
    if len(people) != len(ids) or why_not_together([people[user_id] for user_id in ids]) is not None:
        return None
    targets = sorted({p.target.id for p in people.values()})
    if len(targets) == 1 and await backup_candidates(session, ids, settings, now) != set(ids):
        return None
    introduction = await _insert(
        session, settings, ids, targets[0], now, targets[1] if len(targets) == 2 else None
    )
    if introduction is not None:
        await cache.forget(redis, *ids)
    return introduction


async def _recently_declined(
    session: AsyncSession, room_id: uuid.UUID, settings: Settings, now: datetime
) -> set[uuid.UUID]:
    """People who said no to (or let pass) a seat in this circle during the cooldown."""
    since = now - timedelta(days=settings.introduction_cooldown_days)
    return set(
        await session.scalars(
            select(Participant.user_id)
            .join(Introduction, Introduction.id == Participant.introduction_id)
            .where(
                Introduction.room_id == room_id,
                Introduction.state.in_(("declined", "expired")),
                Introduction.closed_at > since,
            )
        )
    )


async def invite(
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    room_id: uuid.UUID,
    user_id: uuid.UUID,
    now: datetime | None = None,
) -> Introduction | None:
    """Offer one free seat in an open circle to one waiting person who fits every member."""
    now = now or utcnow()
    requests = await _waiting_requests(session, [user_id])
    await partners.lock_people(session, [user_id])
    room = await session.get(Room, room_id, with_for_update=True)
    if not requests or room is None or room.kind != "circle" or room.closed_at is not None:
        return None
    members = await _members(session, room_id)
    if (
        not members
        or len(members) >= room.capacity
        or await session.get(RoomMember, (room_id, user_id)) is not None
    ):
        return None
    if requests[0].language_id not in languages(room):
        return None
    if not room.second_language_id and not await backup_candidates(session, [user_id], settings, now):
        return None
    if user_id in await _recently_declined(session, room_id, settings, now):
        return None
    people = await matching.load_people(session, members, now, wait_for_tags=False, settings=settings)
    people.update(await matching.load_people(session, [user_id], now, settings=settings))
    if user_id not in people or len(people) != len(members) + 1:
        return None
    if {p.target.id for p in people.values()} != languages(room):
        return None
    if why_not_joining(people[user_id], [people[member] for member in members]) is not None:
        return None
    introduction = await _insert(
        session, settings, [user_id], room.language_id, now, room.second_language_id, room_id=room_id
    )
    if introduction is not None:
        await cache.forget(redis, user_id)
    return introduction


async def complete(
    session: AsyncSession,
    introduction: Introduction,
    participants: list[Participant],
    settings: Settings,
    now: datetime,
) -> None:
    """Everyone said yes. A new circle opens its room; a seat joins the existing one, if it's still free
    and the newcomer still fits every member. Same transaction, every check in PostgreSQL."""
    ids = [participant.user_id for participant in participants]
    requests = list(
        await session.scalars(
            select(MatchRequest)
            .where(
                MatchRequest.user_id.in_(ids),
                MatchRequest.format == "circle",
                MatchRequest.state.in_(("waiting", "paused")),
            )
            .order_by(MatchRequest.user_id)
            .with_for_update()
        )
    )
    await partners.lock_people(session, ids)
    for participant in participants:  # closed either way; and so not counted as "no room" by the recheck
        participant.open = False
    await session.flush()
    full = await service.full_formats(session, ids, settings)
    if any("circle" in full.get(uid, set()) for uid in ids):
        await service._close(session, introduction, "cancelled", now)
        return
    if not introduction.second_language_id and await backup_candidates(session, ids, settings, now) != set(
        ids
    ):
        await service._close(session, introduction, "cancelled", now)
        return
    if introduction.room_id is None:
        room = await _open_room(session, introduction, ids, now, settings)
    else:
        room = await _take_seat(session, introduction, ids[0], now, settings)
    if room is None:
        return
    service._move(introduction, "accepted", now)
    for user_id in ids:
        session.add(RoomMember(room_id=room.id, user_id=user_id, kind="circle"))
    for request in requests:
        request.state, request.paused_reason, request.expiries_in_a_row = "matched", None, 0
    await session.flush()
    record(
        session,
        "introduction.accepted",
        actor_type="system",
        subject_type="introduction",
        subject_id=introduction.id,
        details={"format": "circle", "seat": introduction.room_id is not None},
    )


async def _open_room(
    session: AsyncSession, introduction: Introduction, ids: list[uuid.UUID], now: datetime, settings: Settings
) -> Room | None:
    people = await matching.load_people(session, ids, now, wait_for_tags=False, settings=settings)
    reason = "not_ready" if len(people) != len(ids) else why_not_together([people[i] for i in ids])
    if {p.target.id for p in people.values()} != languages(introduction):
        reason = "language"
    if reason is not None:
        logger.info("circle cancelled at the final yes: %s", reason)
        await service._close(session, introduction, "cancelled", now)
        return None
    room = Room(
        kind="circle",
        language_id=introduction.language_id,
        second_language_id=introduction.second_language_id,
        circle_kind=introduction.circle_kind,
        capacity=CIRCLE_CAPACITY,
        introduction_id=introduction.id,
    )
    session.add(room)
    await session.flush()
    return room


async def _take_seat(
    session: AsyncSession, introduction: Introduction, newcomer: uuid.UUID, now: datetime, settings: Settings
) -> Room | None:
    """The last-seat race ends here: the room row is locked, so two newcomers are counted one after the
    other and only one can take the last place."""
    room = await session.get(Room, introduction.room_id, with_for_update=True)
    members = await _members(session, room.id) if room is not None else []
    if room is None or room.closed_at is not None or len(members) >= room.capacity:
        await service._close(session, introduction, "cancelled", now)
        return None
    people = await matching.load_people(
        session, [newcomer, *members], now, wait_for_tags=False, settings=settings
    )
    fits = newcomer in people and len(people) == len(members) + 1
    if (
        not fits
        or {p.target.id for p in people.values()} != languages(room)
        or why_not_joining(people[newcomer], [people[member] for member in members])
    ):
        await service._close(session, introduction, "cancelled", now)
        return None
    return room


async def run(
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    now: datetime | None = None,
    limit: int = service.SWEEP_BATCH,
) -> int:
    """One circle pass: first free seats in open circles (one invitation per circle at a time), then new
    circles around whoever has waited longest. Each offer commits on its own."""
    now = now or utcnow()
    if not settings.matching_on:
        return 0
    async with sessions() as session:
        offset = await _offset(redis, "requests")
        query = (
            select(MatchRequest.user_id)
            .where(MatchRequest.format == "circle", MatchRequest.state == "waiting")
            .order_by(_has_circle(), MatchRequest.waiting_since, MatchRequest.user_id)
            .limit(limit + 1)
        )
        batch = list(await session.scalars(query.offset(offset)))
        if not batch and offset:
            offset = 0
            batch = list(await session.scalars(query))
        await _advance(redis, "requests", offset, limit, len(batch))
    queue = batch[:limit]
    made = 0
    for exchange in (True, False):
        made += await _fill_seats(sessions, redis, settings, now, limit, exchange, queue)
        made += await _pass(sessions, redis, settings, now, queue, exchange)
    return made


def _has_circle() -> ColumnElement[bool]:
    return MatchRequest.user_id.in_(
        select(RoomMember.user_id).where(RoomMember.kind == "circle", RoomMember.left_at.is_(None))
    )


async def _offset(redis: Redis, name: str) -> int:
    from redis.exceptions import RedisError

    try:
        return int(await redis.get(f"match:{RULES_VERSION}:circle:{name}") or 0)
    except (ValueError, RedisError):
        return 0


async def _advance(redis: Redis, name: str, offset: int, limit: int, count: int) -> None:
    from redis.exceptions import RedisError

    try:
        await redis.set(
            f"match:{RULES_VERSION}:circle:{name}", offset + limit if count > limit else 0, ex=3600
        )
    except RedisError:
        logger.warning("Circle sweep cursor unavailable")


async def _pass(
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    now: datetime,
    queue: list[uuid.UUID],
    exchange: bool,
) -> int:
    made = 0
    async with sessions() as session:
        eligible = set(queue) if exchange else await backup_candidates(session, queue, settings, now)
        avoided = await recent_groups(session, queue, settings, now)
    for user_id in queue:
        if user_id not in eligible:
            continue
        async with sessions() as session:
            if await _busy(session, user_id):
                continue
            ranked = await search.ranked_for(
                session, redis, user_id, "circle", now, pool="waiting", fresh=True
            )
            busy = set(
                await session.scalars(
                    select(Participant.user_id).where(
                        Participant.open,
                        Participant.format == "circle",
                        Participant.user_id.in_([r.id for r in ranked]),
                    )
                )
            )
            free = [r.id for r in ranked if r.id not in busy and (exchange or r.id in eligible)]
            people = await matching.load_people(session, [user_id, *free], now)
            if user_id not in people:
                continue
            if not exchange:
                allowed = await backup_candidates(session, free, settings, now)
                free = [u for u in free if u in allowed]
            group = form(
                people[user_id], [people[i] for i in free if i in people], exchange=exchange, avoided=avoided
            )
            if group and await offer_new(session, redis, settings, [person.id for person in group], now):
                await session.commit()
                made += 1
            else:
                await session.rollback()
    return made


async def _busy(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return bool(
        await session.scalar(
            select(Participant.user_id).where(
                Participant.user_id == user_id, Participant.open, Participant.format == "circle"
            )
        )
    )


async def _fill_seats(
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    now: datetime,
    limit: int,
    exchange: bool,
    queue: list[uuid.UUID],
) -> int:
    members = func.count(RoomMember.user_id).filter(RoomMember.left_at.is_(None))
    pending = select(Introduction.room_id).where(
        Introduction.state == "offered", Introduction.room_id.is_not(None)
    )
    async with sessions() as session:
        name = "exchange" if exchange else "backup"
        offset = await _offset(redis, name)
        rooms = list(
            await session.execute(
                select(Room.id, Room.language_id, Room.second_language_id)
                .where(Room.circle_kind == ("exchange" if exchange else "same_language"))
                .join(RoomMember, RoomMember.room_id == Room.id)
                .where(Room.kind == "circle", Room.closed_at.is_(None), Room.id.not_in(pending))
                .group_by(Room.id)
                .having(members > 0, members < Room.capacity)
                .order_by(Room.created_at, Room.id)
                .limit(limit + 1)
                .offset(offset)
            )
        )
        await _advance(redis, name, offset, limit, len(rooms))
        rooms = rooms[:limit]
    made = 0
    for room_id, language_id, second in rooms:
        async with sessions() as session:
            seated = list(
                await session.scalars(
                    select(UserLanguage.language_id).where(
                        UserLanguage.is_active, UserLanguage.user_id.in_(await _members(session, room_id))
                    )
                )
            )
            preferred = second if second and seated.count(second) < seated.count(language_id) else language_id
            waiting = list(
                await session.scalars(
                    select(MatchRequest.user_id)
                    .where(
                        MatchRequest.format == "circle",
                        MatchRequest.state == "waiting",
                        MatchRequest.language_id.in_([language_id, second]),
                        MatchRequest.user_id.in_(queue),
                    )
                    .order_by(
                        _has_circle(),
                        (MatchRequest.language_id != preferred),
                        MatchRequest.waiting_since,
                        MatchRequest.user_id,
                    )
                    .limit(limit)
                )
            )
            for user_id in waiting:
                if not await _busy(session, user_id) and await invite(
                    session, redis, settings, room_id, user_id, now
                ):
                    await session.commit()
                    made += 1
                    break
            else:
                await session.rollback()
    return made


async def leave_for_block(
    session: AsyncSession, redis: Redis, blocker: uuid.UUID, blocked: uuid.UUID, now: datetime
) -> bool:
    """Brief 4.5 (proposed): when two people in the same circle block each other, the person who blocks
    leaves this circle and is first in line for another. The others see only that someone left. True if
    the blocker left a circle."""
    shared = list(
        await session.scalars(
            select(RoomMember.room_id)
            .join(Room, Room.id == RoomMember.room_id)
            .where(
                RoomMember.user_id == blocker,
                RoomMember.kind == "circle",
                RoomMember.left_at.is_(None),
                Room.closed_at.is_(None),
                RoomMember.room_id.in_(
                    select(RoomMember.room_id).where(
                        RoomMember.user_id == blocked, RoomMember.left_at.is_(None)
                    )
                ),
            )
        )
    )
    if not shared:
        return False
    for room_id in sorted(shared):
        membership = await session.get(RoomMember, (room_id, blocker), with_for_update=True)
        if membership:
            membership.left_at, membership.left_reason = now, "left"
    request = await service.open_request(session, blocker, "circle")
    if request is None:
        language_id = await session.scalar(
            select(UserLanguage.language_id).where(UserLanguage.user_id == blocker, UserLanguage.is_active)
        )
        request = MatchRequest(user_id=blocker, format="circle", language_id=language_id)
        session.add(request)
    request.state, request.paused_reason = "waiting", None
    request.waiting_since = now - timedelta(days=WAIT_BONUS_DAYS)
    await session.flush()
    await cache.forget(redis, blocker)
    return True


async def cancel_seats_between(
    session: AsyncSession, blocker: uuid.UUID, blocked: uuid.UUID, now: datetime
) -> None:
    """A seat invitation for one of them to a circle the other is in ends at once."""
    for person, other in ((blocker, blocked), (blocked, blocker)):
        for introduction in await service._open_introductions(session, person, "circle"):
            if introduction.room_id is not None and other in await _members(session, introduction.room_id):
                await service._close(session, introduction, "cancelled", now)
