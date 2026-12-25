"""Partner introductions (MAT-01, 02, 07 to 10): requests, offers, answers, expiry, cooldowns, endings.

One state machine (`TRANSITIONS`) and one lock order for every write that touches more than one row:
the introduction first, then match requests by user id ascending, then people (`partners.lock_people`),
then rooms. A unique index guards open requests and introductions per person and format.
Partner capacity is counted from all current memberships under person locks.

Every action is idempotent: answering twice, cancelling twice or asking twice changes nothing more.
Expiry is decided by server time whenever an introduction is read or acted on, not only by the sweep.
"""

import logging
import uuid
from collections.abc import Collection
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from redis.asyncio import Redis
from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import aliased

from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import conflict, not_found
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.audit.service import record
from heloyu.modules.introductions import partners
from heloyu.modules.introductions.models import Introduction, MatchRequest, PairExclusion
from heloyu.modules.introductions.models import IntroductionParticipant as Participant
from heloyu.modules.introductions.relationships import Relationships
from heloyu.modules.introductions.schemas import (
    FactOut,
    FormatStateOut,
    IntroductionOut,
    IntroductionSummaryOut,
    MatchingOut,
    RoomSummaryOut,
    Suggestion,
)
from heloyu.modules.languages.models import Language
from heloyu.modules.matching import cache, search
from heloyu.modules.matching import service as matching
from heloyu.modules.matching.engine.explain import shared_facts
from heloyu.modules.matching.engine.rules import VERSION as RULES_VERSION
from heloyu.modules.media import service as media
from heloyu.modules.media.models import MediaObject
from heloyu.modules.profiles import me as profile_view
from heloyu.modules.profiles.models import Preferences, UserLanguage, UserSettings
from heloyu.modules.profiles.schemas import PersonOut
from heloyu.modules.profiles.visibility import photo_visible
from heloyu.modules.questions.service import ready_many
from heloyu.modules.rooms.models import CloseGrant, Room, RoomMember
from heloyu.modules.switches.service import is_paused

logger = logging.getLogger(__name__)

TRANSITIONS: dict[str, frozenset[str]] = {
    "offered": frozenset({"accepted", "declined", "expired", "cancelled"}),
    "accepted": frozenset(),
    "declined": frozenset(),
    "expired": frozenset(),
    "cancelled": frozenset(),
}
SWEEP_BATCH = 200


def _move(introduction: Introduction, state: str, now: datetime) -> None:
    if state not in TRANSITIONS[introduction.state]:
        raise conflict("introduction_closed", "This introduction has already ended.")
    introduction.state = state
    introduction.closed_at = now


def _pair(a: uuid.UUID, b: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    return (a, b) if a < b else (b, a)


# --- the hooks matching uses ------------------------------------------------------------------------
async def exclusions(
    session: AsyncSession, ids: Collection[uuid.UUID], now: datetime
) -> dict[uuid.UUID, set[uuid.UUID]]:
    """Pairs in their cooldown, and pairs that must never be introduced again."""
    found: dict[uuid.UUID, set[uuid.UUID]] = {}
    rows = await session.execute(
        select(PairExclusion.user_low, PairExclusion.user_high).where(
            or_(PairExclusion.user_low.in_(ids), PairExclusion.user_high.in_(ids)),
            or_(PairExclusion.until.is_(None), PairExclusion.until > now),
        )
    )
    for low, high in rows.all():
        found.setdefault(low, set()).add(high)
        found.setdefault(high, set()).add(low)
    return found


async def full_formats(
    session: AsyncSession, ids: Collection[uuid.UUID], settings: Settings | None = None
) -> dict[uuid.UUID, set[str]]:
    """No room for another: a circle, no partner place (CIR-10: the limit on active partners or the cap on
    all of them; `partners.py`), or an introduction already open in the format. With the caller's
    settings when given (the offer and the final yes, under the people locks), else the process's."""
    full: dict[uuid.UUID, set[str]] = {}
    for (user_id,) in await session.execute(
        select(RoomMember.user_id)
        .where(RoomMember.user_id.in_(ids), RoomMember.kind == "circle", RoomMember.left_at.is_(None))
        .group_by(RoomMember.user_id)
        .having(func.count() >= (settings or get_settings()).circle_limit)
    ):
        full.setdefault(user_id, set()).add("circle")
    for user_id in await partners.without_place(session, ids, settings or get_settings()):
        full.setdefault(user_id, set()).add("partner")
    for user_id, format in await session.execute(
        select(Participant.user_id, Participant.format).where(Participant.user_id.in_(ids), Participant.open)
    ):
        full.setdefault(user_id, set()).add(format)
    return full


async def waiting(session: AsyncSession, ids: Collection[uuid.UUID]) -> dict[uuid.UUID, datetime]:
    rows = await session.execute(
        select(MatchRequest.user_id, func.min(MatchRequest.waiting_since))
        .where(MatchRequest.user_id.in_(ids), MatchRequest.state == "waiting")
        .group_by(MatchRequest.user_id)
    )
    return dict(rows.all())


def waiting_pool(format: str) -> Select[uuid.UUID]:
    return select(MatchRequest.user_id).where(MatchRequest.format == format, MatchRequest.state == "waiting")


matching.POOLS["waiting"] = waiting_pool
matching.EXCLUSIONS.append(exclusions)
matching.FULL_FORMATS.append(full_formats)
matching.WAITING.append(waiting)


# --- requests ------------------------------------------------------------------------------------
async def open_request(
    session: AsyncSession, user_id: uuid.UUID, format: str, lock: bool = False
) -> MatchRequest | None:
    query = select(MatchRequest).where(
        MatchRequest.user_id == user_id,
        MatchRequest.format == format,
        MatchRequest.state.in_(("waiting", "paused")),
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def start(
    session: AsyncSession, redis: Redis, user_id: uuid.UUID, format: str, settings: Settings | None = None
) -> MatchRequest:
    """Ask to be introduced, or resume after a pause. Idempotent. Never widens anything by itself.
    Someone with no partner place (an active partner, or the cap) can't ask for a partner (CIR-10)."""
    request = await open_request(session, user_id, format, lock=True)
    if format == "partner":
        # Under the person's lock (after the request, as everywhere), so a break ending at the same
        # moment either sees this request and closes it, or is seen here and refuses it.
        await partners.lock_people(session, [user_id])
        await _needs_place(session, user_id, settings or get_settings())
    else:
        await partners.lock_people(session, [user_id])
        if request is None:
            request = await open_request(session, user_id, format)
        if request is None and "circle" in (await full_formats(session, [user_id], settings)).get(
            user_id, set()
        ):
            raise conflict("circles_full", "Leave a circle before joining another.")
    if request is not None:
        if request.state == "paused":
            request.state, request.paused_reason, request.expiries_in_a_row = "waiting", None, 0
        await session.flush()
        await cache.forget(redis, user_id)
        return request
    target = await session.scalar(
        select(UserLanguage).where(UserLanguage.user_id == user_id, UserLanguage.is_active)
    )
    preferences = await session.get(Preferences, user_id)
    if target is None or preferences is None:
        raise conflict("onboarding_unfinished", "Finish setting up first.")
    if format not in preferences.formats:
        raise conflict("format_not_chosen", "Choose this format in your preferences first.")
    request = MatchRequest(user_id=user_id, format=format, language_id=target.language_id)
    try:
        async with session.begin_nested():  # the row belongs to the savepoint: a clash undoes only it
            session.add(request)
            await session.flush()
    except IntegrityError:  # a second device asked at the same moment: theirs stands
        existing = await open_request(session, user_id, format)
        if existing is None:  # pragma: no cover - the unique index only fails when one exists
            raise
        return existing
    await cache.forget(redis, user_id)
    return request


async def _needs_place(session: AsyncSession, user_id: uuid.UUID, settings: Settings) -> None:
    found = (await partners.counts(session, [user_id], open_introductions=False))[user_id]
    reason = partners.no_place(found, settings)
    if reason == "partners_full":
        raise conflict("partners_full", "You have as many partners as Heloyu allows for now.")
    if reason == "partner_active":
        raise conflict("partner_active", "You have reached the active partner limit for now.")


async def pause(session: AsyncSession, redis: Redis, user_id: uuid.UUID, format: str) -> MatchRequest | None:
    """No new introductions until resumed. An introduction already open stays open."""
    request = await open_request(session, user_id, format, lock=True)
    if request is not None and request.state == "waiting":
        request.state, request.paused_reason = "paused", "self"
        await session.flush()
    await cache.forget(redis, user_id)
    return request


async def cancel(
    session: AsyncSession, redis: Redis, user_id: uuid.UUID, format: str, now: datetime | None = None
) -> None:
    """Stop looking. An open introduction in this format is cancelled; the other person keeps their place."""
    now = now or utcnow()
    for introduction in await _open_introductions(session, user_id, format):
        await _close(session, introduction, "cancelled", now, by=user_id)
    request = await open_request(session, user_id, format, lock=True)
    if request is not None:
        request.state, request.paused_reason = "cancelled", None
    await session.flush()
    await cache.forget(redis, user_id)


async def _open_introductions(
    session: AsyncSession, user_id: uuid.UUID, format: str | None = None
) -> list[Introduction]:
    query = (
        select(Introduction)
        .join(Participant, Participant.introduction_id == Introduction.id)
        .where(Participant.user_id == user_id, Introduction.state == "offered")
        .order_by(Introduction.id)
        .with_for_update(of=Introduction)
    )
    if format is not None:
        query = query.where(Introduction.format == format)
    return list(await session.scalars(query))


# --- offers --------------------------------------------------------------------------------------
async def _quiet_until(session: AsyncSession, user_id: uuid.UUID, now: datetime) -> datetime | None:
    """When an e-mail about a new introduction may go: now, after quiet hours, or never (turned off).
    Someone who never opened Settings has no row yet: their defaults apply (quiet 22:00 to 08:00, on)."""
    settings = await session.get(UserSettings, user_id) or UserSettings(
        user_id=user_id,
        quiet_hours=True,
        quiet_start=time(22, 0),
        quiet_end=time(8, 0),
        notify_new_introductions=True,
    )
    if not settings.notify_new_introductions:
        return None
    preferences = await session.get(Preferences, user_id)
    if not settings.quiet_hours or preferences is None:
        return now
    try:
        zone = ZoneInfo(preferences.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo("UTC")
    local = now.astimezone(zone)
    start, end = settings.quiet_start, settings.quiet_end
    clock = local.time()
    quiet = (start <= clock or clock < end) if start > end else (start <= clock < end)
    if not quiet:
        return now
    day = local.date() if clock < end else local.date() + timedelta(days=1)
    return datetime.combine(day, end, tzinfo=zone).astimezone(now.tzinfo)


async def offer(
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    a: uuid.UUID,
    b: uuid.UUID,
    now: datetime | None = None,
) -> Introduction | None:
    """Introduce two waiting people as partners, if every hard filter still holds in PostgreSQL. Returns
    None (and changes nothing) when it no longer fits; the caller tries the next candidate."""
    now = now or utcnow()
    requests = list(
        await session.scalars(
            select(MatchRequest)
            .where(
                MatchRequest.user_id.in_((a, b)),
                MatchRequest.format == "partner",
                MatchRequest.state == "waiting",
            )
            .order_by(MatchRequest.user_id)
            .with_for_update()
        )
    )
    if len(requests) != 2:
        return None
    await partners.lock_people(session, (a, b))  # then count again: two offers at once can't pass the cap
    # Every hard filter again, places included, counted with these settings under the people locks.
    if await matching.recheck(session, a, b, "partner", now, settings=settings) is not None:
        return None
    introduction = Introduction(
        format="partner",
        language_id=requests[0].language_id,
        rules_version=RULES_VERSION,
        created_at=now,
        expires_at=now + timedelta(hours=settings.introduction_ttl_hours),
    )
    notify_after = {user_id: await _quiet_until(session, user_id, now) for user_id in (a, b)}
    try:
        async with session.begin_nested():  # every row belongs to the savepoint: a clash undoes only it
            session.add(introduction)
            await session.flush()
            for user_id in (a, b):
                session.add(
                    Participant(
                        introduction_id=introduction.id,
                        user_id=user_id,
                        format="partner",
                        notify_after=notify_after[user_id],
                    )
                )
            await session.flush()
    except IntegrityError:  # one of them got another introduction a moment ago
        return None
    record(
        session,
        "introduction.offered",
        actor_type="system",
        subject_type="introduction",
        subject_id=introduction.id,
    )
    await cache.forget(redis, a, b)
    return introduction


async def run(
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    settings: Settings,
    now: datetime | None = None,
    limit: int = SWEEP_BATCH,
) -> int:
    """One pass: whoever has waited longest is offered their best candidate who is also waiting and free.
    Each offer commits on its own, so one failure never undoes another."""
    now = now or utcnow()
    if not settings.matching_on:
        return 0
    from redis.exceptions import RedisError

    # Seekers without partners lead each traversal. The cursor is only a scheduling hint.
    cursor = f"match:{RULES_VERSION}:partner:sweep"
    try:
        offset = int(await redis.get(cursor) or 0)
    except (RedisError, ValueError):
        offset = 0
    async with sessions() as session:
        partnered = select(RoomMember.user_id).where(
            RoomMember.kind == "partner", RoomMember.left_at.is_(None)
        )
        query = (
            select(MatchRequest.user_id)
            .where(MatchRequest.format == "partner", MatchRequest.state == "waiting")
            .order_by(MatchRequest.user_id.in_(partnered), MatchRequest.waiting_since, MatchRequest.user_id)
            .limit(limit + 1)
        )
        queue = list(await session.scalars(query.offset(offset)))
        if not queue and offset:
            offset = 0
            queue = list(await session.scalars(query))
        try:
            await redis.set(cursor, offset + limit if len(queue) > limit else 0, ex=3600)
        except RedisError:
            logger.warning("Partner sweep cursor unavailable")
        queue = queue[:limit]
    made = 0
    for user_id in queue:
        async with sessions() as session:
            if await session.scalar(
                select(Participant.user_id).where(
                    Participant.user_id == user_id, Participant.open, Participant.format == "partner"
                )
            ):
                continue
            ranked = await search.ranked_for(
                session, redis, user_id, "partner", now, pool="waiting", fresh=True
            )
            if not ranked:
                continue
            available = set(
                await session.scalars(
                    select(MatchRequest.user_id).where(
                        MatchRequest.user_id.in_([item.id for item in ranked]),
                        MatchRequest.format == "partner",
                        MatchRequest.state == "waiting",
                    )
                )
            )
            for item in ranked:
                if item.id in available and await offer(session, redis, settings, user_id, item.id, now):
                    await session.commit()
                    made += 1
                    break
            else:
                await session.rollback()
    return made


# --- answers -------------------------------------------------------------------------------------
async def _load(
    session: AsyncSession, introduction_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[Introduction, list[Participant]]:
    """The introduction, locked, with its participants. 404 for anyone who isn't in it."""
    introduction = await session.get(Introduction, introduction_id, with_for_update=True)
    if introduction is None:
        raise not_found("introduction")
    participants = list(
        await session.scalars(
            select(Participant)
            .where(Participant.introduction_id == introduction_id)
            .order_by(Participant.user_id)
        )
    )
    if user_id not in {participant.user_id for participant in participants}:
        raise not_found("introduction")
    return introduction, participants


async def settle(
    session: AsyncSession,
    introduction: Introduction,
    settings: Settings,
    now: datetime,
    answering: uuid.UUID | None = None,
) -> bool:
    """Expires an offered introduction whose time is up, by server time. True if it just expired.
    Someone `answering` too late did answer: it doesn't count towards their gentle pause."""
    if introduction.state == "offered" and now >= introduction.expires_at:
        await _close(session, introduction, "expired", now, by=answering, settings=settings)
        return True
    return False


async def respond(
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    user_id: uuid.UUID,
    introduction_id: uuid.UUID,
    accept: bool,
    now: datetime | None = None,
    keep_waiting: bool = False,
) -> Introduction:
    """Say hello (accept) or Not now (decline). Idempotent per person; the other side's answer is never
    revealed, and a decline never says who or why."""
    now = now or utcnow()
    introduction, participants = await _load(session, introduction_id, user_id)
    if await settle(session, introduction, settings, now, answering=user_id):
        await session.flush()
        raise conflict("introduction_expired", "This introduction has ended.")
    me = next(participant for participant in participants if participant.user_id == user_id)
    wanted = "accepted" if accept else "declined"
    if me.response == wanted:
        return introduction  # the same answer again: nothing changes
    if introduction.state != "offered" or me.response != "pending":
        raise conflict("introduction_closed", "This introduction has already ended.")
    if keep_waiting:
        preference = await session.get(Preferences, user_id, with_for_update=True)
        if accept or introduction.circle_kind != "same_language" or preference is None:
            raise conflict("backup_required", "Only available for a same-language circle.")
        preference.exchange_only = True
    me.response, me.responded_at = wanted, now
    if not accept:
        await _close(session, introduction, "declined", now, by=user_id, settings=settings)
    elif all(participant.response == "accepted" for participant in participants):
        if introduction.format == "circle":
            from heloyu.modules.introductions import circles

            await circles.complete(session, introduction, participants, settings, now)
        else:
            await _complete(session, redis, introduction, participants, settings, now)
    await session.flush()
    await cache.forget(redis, *(participant.user_id for participant in participants))
    return introduction


async def withdraw_yes(
    session: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    introduction_id: uuid.UUID,
    now: datetime | None = None,
) -> Introduction:
    """ "Take it back" (brief §5.3): a yes becomes undecided again while the introduction is open. The
    other person never knew about the yes, so they learn nothing now either. Idempotent."""
    now = now or utcnow()
    introduction, participants = await _load(session, introduction_id, user_id)
    if await settle(session, introduction, settings, now, answering=user_id):
        await session.flush()
        raise conflict("introduction_expired", "This introduction has ended.")
    me = next(participant for participant in participants if participant.user_id == user_id)
    if introduction.state != "offered":
        raise conflict("introduction_closed", "This introduction has already ended.")
    if me.response == "accepted":
        me.response, me.responded_at = "pending", None
        await session.flush()
    return introduction


async def _complete(
    session: AsyncSession,
    redis: Redis,
    introduction: Introduction,
    participants: list[Participant],
    settings: Settings,
    now: datetime,
) -> None:
    """The final yes: recheck everything in PostgreSQL, then open the room in this same transaction."""
    ids = [participant.user_id for participant in participants]
    requests = list(
        await session.scalars(
            select(MatchRequest)
            .where(
                MatchRequest.user_id.in_(ids),
                MatchRequest.format == introduction.format,
                MatchRequest.state.in_(("waiting", "paused")),
            )
            .order_by(MatchRequest.user_id)
            .with_for_update()
        )
    )
    if introduction.format == "partner":
        await partners.lock_people(session, ids)
    for participant in participants:  # closed either way; and so not counted as "no room" by the recheck
        participant.open = False  # nor counted twice towards the cap below
    await session.flush()
    # The limit on active partners was checked at the offer; only the cap counts now (CIR-10, rule 5).
    reason = await matching.recheck(
        session, ids[0], ids[1], introduction.format, now, capacity=False, settings=settings
    )
    if reason is None:
        found = await partners.counts(session, ids)
        if any(partners.no_place(found[user_id], settings, final=True) for user_id in ids):
            reason = "capacity"
    if reason is not None:
        logger.info("introduction cancelled at the final yes: %s", reason)
        await _close(session, introduction, "cancelled", now)
        return
    _move(introduction, "accepted", now)
    room = Room(
        kind=introduction.format,
        language_id=introduction.language_id,
        capacity=len(ids),
        introduction_id=introduction.id,
    )
    session.add(room)
    await session.flush()
    for user_id in ids:
        session.add(RoomMember(room_id=room.id, user_id=user_id, kind=introduction.format))
    for request in requests:
        request.state, request.paused_reason, request.expiries_in_a_row = "matched", None, 0
    await session.flush()
    record(
        session,
        "introduction.accepted",
        actor_type="system",
        subject_type="introduction",
        subject_id=introduction.id,
    )


async def _close(
    session: AsyncSession,
    introduction: Introduction,
    state: str,
    now: datetime,
    by: uuid.UUID | None = None,
    settings: Settings | None = None,
) -> None:
    """Declined, expired or cancelled: everyone goes back to waiting with their place kept.
    "Not now" and expiry keep the pair apart for the cooldown; two expiries in a row pause gently."""
    _move(introduction, state, now)
    participants = list(
        await session.scalars(
            select(Participant)
            .where(Participant.introduction_id == introduction.id)
            .order_by(Participant.user_id)
        )
    )
    for participant in participants:
        participant.open = False
    ids = [participant.user_id for participant in participants]
    requests = {
        request.user_id: request
        for request in await session.scalars(
            select(MatchRequest)
            .where(
                MatchRequest.user_id.in_(ids),
                MatchRequest.format == introduction.format,
                MatchRequest.state.in_(("waiting", "paused")),
            )
            .order_by(MatchRequest.user_id)
            .with_for_update()
        )
    }
    cooldown = settings.introduction_cooldown_days if settings else 90
    if state in ("declined", "expired") and introduction.format == "partner" and len(ids) == 2:
        await exclude(
            session,
            ids[0],
            ids[1],
            "not_now" if state == "declined" else "expired",
            now + timedelta(days=cooldown),
        )
    if state == "expired":
        limit = settings.introduction_expiries_before_pause if settings else 2
        for participant in participants:
            request = requests.get(participant.user_id)
            if request is None:
                continue
            if participant.response == "pending" and participant.user_id != by:
                request.expiries_in_a_row += 1
                if request.expiries_in_a_row >= limit and request.state == "waiting":
                    request.state, request.paused_reason = "paused", "expired_twice"
            else:
                request.expiries_in_a_row = 0
    elif state == "declined" and by is not None and by in requests:
        requests[by].expiries_in_a_row = 0  # an answer, even "Not now", is an answer
    record(
        session,
        f"introduction.{state}",
        actor_type="system",
        subject_type="introduction",
        subject_id=introduction.id,
    )
    await session.flush()


async def exclude(
    session: AsyncSession, a: uuid.UUID, b: uuid.UUID, reason: str, until: datetime | None
) -> None:
    """Keeps a pair apart. "Never" (blocks, endings) always wins over a cooldown, and a longer cooldown
    over a shorter one."""
    low, high = _pair(a, b)
    row = await session.get(PairExclusion, (low, high), with_for_update=True)
    if row is None:
        session.add(PairExclusion(user_low=low, user_high=high, reason=reason, until=until))
    elif row.until is not None and (until is None or until > row.until):
        row.reason, row.until = reason, until
    await session.flush()


async def sweep(session: AsyncSession, settings: Settings, now: datetime | None = None) -> int:
    """Expires offered introductions whose time is up (reads and actions also do this themselves)."""
    now = now or utcnow()
    due = list(
        await session.scalars(
            select(Introduction)
            .where(Introduction.state == "offered", Introduction.expires_at <= now)
            .order_by(Introduction.id)
            .limit(SWEEP_BATCH)
            .with_for_update(skip_locked=True)
        )
    )
    for introduction in due:
        await _close(session, introduction, "expired", now, settings=settings)
    await session.commit()
    return len(due)


# --- endings and safety ----------------------------------------------------------------------------
async def end_partnership(
    session: AsyncSession,
    redis: Redis,
    user_id: uuid.UUID,
    now: datetime | None = None,
    room_id: uuid.UUID | None = None,
) -> None:
    """End one partnership: the one in `room_id`, or the only one. With several and no room it refuses
    (409 `several_partnerships`) and never guesses (CIR-10). The pair is never introduced again
    automatically; each may ask for someone new. Idempotent: nothing to end is not an error, except a
    named room the person isn't a partner in (404)."""
    now = now or utcnow()
    query = select(RoomMember).where(
        RoomMember.user_id == user_id, RoomMember.kind == "partner", RoomMember.left_at.is_(None)
    )
    if room_id is not None:
        query = query.where(RoomMember.room_id == room_id)
    memberships = list(await session.scalars(query))
    if not memberships:
        if room_id is not None:
            raise not_found("room")
        return
    if len(memberships) > 1:
        raise conflict("several_partnerships", "Choose which partnership to end.")
    membership = memberships[0]
    others = list(
        await session.scalars(
            select(RoomMember.user_id).where(
                RoomMember.room_id == membership.room_id,
                RoomMember.user_id != user_id,
                RoomMember.left_at.is_(None),
            )
        )
    )
    await partners.lock_people(session, [user_id, *others])
    await close_room(session, membership.room_id, "ended", now)
    for other in others:
        await exclude(session, user_id, other, "ended", None)
        await cache.forget(redis, other)
    record(
        session,
        "partnership.ended",
        actor_type="user",
        actor_id=user_id,
        subject_type="room",
        subject_id=membership.room_id,
    )
    await cache.forget(redis, user_id)
    await session.flush()


async def close_room(session: AsyncSession, room_id: uuid.UUID, reason: str, now: datetime) -> None:
    room = await session.get(Room, room_id, with_for_update=True)
    if room is None or room.closed_at is not None:
        return
    room.closed_at = now
    await session.execute(
        update(RoomMember)
        .where(RoomMember.room_id == room_id, RoomMember.left_at.is_(None))
        .values(left_at=now, left_reason=reason, on_break_at=None)  # ending a partnership clears a break
    )


async def after_block(
    session: AsyncSession, redis: Redis, blocker: uuid.UUID, blocked: uuid.UUID, now: datetime | None = None
) -> None:
    """In the block's own transaction (brief §2.4): open introductions between them are cancelled, their
    partnership ends, and they are never introduced again. Unblocking restores none of it."""
    now = now or utcnow()
    for introduction in await _open_introductions(session, blocker):
        members = set(
            await session.scalars(
                select(Participant.user_id).where(Participant.introduction_id == introduction.id)
            )
        )
        if blocked in members:
            await _close(session, introduction, "cancelled", now)
    from heloyu.modules.introductions import circles

    await open_request(session, blocker, "circle", lock=True)
    await circles.cancel_seats_between(session, blocker, blocked, now)  # introductions: before people
    await partners.lock_people(session, (blocker, blocked))
    shared = await session.scalars(
        select(RoomMember.room_id)
        .where(RoomMember.user_id == blocker, RoomMember.left_at.is_(None), RoomMember.kind == "partner")
        .where(
            RoomMember.room_id.in_(
                select(RoomMember.room_id).where(RoomMember.user_id == blocked, RoomMember.left_at.is_(None))
            )
        )
    )
    for room_id in list(shared):
        await close_room(session, room_id, "blocked", now)
    await circles.leave_for_block(session, redis, blocker, blocked, now)
    await session.execute(
        update(CloseGrant)
        .where(
            or_(
                (CloseGrant.owner_id == blocker) & (CloseGrant.viewer_id == blocked),
                (CloseGrant.owner_id == blocked) & (CloseGrant.viewer_id == blocker),
            ),
            CloseGrant.revoked_at.is_(None),
        )
        .values(revoked_at=func.greatest(now, CloseGrant.granted_at))
    )
    await exclude(session, blocker, blocked, "blocked", None)
    await cache.forget(redis, blocker, blocked)


async def withdraw(
    session: AsyncSession, redis: Redis | None, user_id: uuid.UUID, now: datetime | None = None
) -> None:
    """Someone restricted, or asking for deletion: their open introductions are cancelled (the others keep
    their place) and their requests stop. Rooms stay as they are until deletion completes."""
    now = now or utcnow()
    for introduction in await _open_introductions(session, user_id):
        await _close(session, introduction, "cancelled", now)
    await session.execute(
        update(MatchRequest)
        .where(MatchRequest.user_id == user_id, MatchRequest.state.in_(("waiting", "paused")))
        .values(state="cancelled", paused_reason=None)
    )
    if redis is not None:
        await cache.forget(redis, user_id)


async def on_deletion(session: AsyncSession, user_id: uuid.UUID, now: datetime | None = None) -> None:
    """Before a deleted person's rows go: anything still open is cancelled, and every room they were in
    loses them. A partner room closes; a circle carries on with the others (4.5)."""
    now = now or utcnow()
    await withdraw(session, None, user_id, now)
    rooms = list(
        await session.execute(
            select(RoomMember.room_id, RoomMember.kind).where(
                RoomMember.user_id == user_id, RoomMember.left_at.is_(None)
            )
        )
    )
    partner_rooms = [room_id for room_id, kind in rooms if kind == "partner"]
    affected = {user_id} | set(
        await session.scalars(
            select(RoomMember.user_id).where(
                RoomMember.room_id.in_(partner_rooms), RoomMember.left_at.is_(None)
            )
        )
    )
    await partners.lock_people(session, affected)
    for room_id, kind in rooms:
        if kind == "partner":
            await close_room(session, room_id, "deleted", now)
        else:
            await session.execute(
                update(RoomMember)
                .where(RoomMember.room_id == room_id, RoomMember.user_id == user_id)
                .values(left_at=now, left_reason="deleted")
            )
    await session.flush()


# --- e-mail -----------------------------------------------------------------------------------------
# The wall clock can step back by up to a second (seen on WSL2 hosts): an e-mail due "now" at the offer
# still goes at once, not a pass later. A few seconds early after quiet hours wakes nobody.
CLOCK_STEP = timedelta(seconds=5)


async def due_notices(session: AsyncSession, now: datetime) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """Claims the e-mails that may go now (at most once each): open introductions only, after quiet hours."""
    rows = await session.execute(
        update(Participant)
        .where(
            Participant.open,
            Participant.notified_at.is_(None),
            Participant.notify_after.is_not(None),
            Participant.notify_after <= now + CLOCK_STEP,
            Participant.response == "pending",
            Participant.introduction_id.in_(
                select(Introduction.id).where(Introduction.state == "offered", Introduction.expires_at > now)
            ),
        )
        .values(notified_at=now)
        .returning(Participant.introduction_id, Participant.user_id)
    )
    found = [(introduction_id, user_id) for introduction_id, user_id in rows.all()]
    await session.commit()
    return found


# --- what the app reads --------------------------------------------------------------------------
async def matching_out(
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    user_id: uuid.UUID,
    now: datetime | None = None,
) -> MatchingOut:
    now = now or utcnow()
    available = settings.matching_on and not await is_paused(session, "matching")
    preferences = await session.get(Preferences, user_id)
    chosen = set(preferences.formats) if preferences else set()
    ready = user_id in await ready_many(session, [user_id])
    requests = {
        request.format: request
        for request in await session.scalars(
            select(MatchRequest).where(
                MatchRequest.user_id == user_id, MatchRequest.state.in_(("waiting", "paused"))
            )
        )
    }
    rooms = await room_summaries(session, user_id)
    places = (await partners.counts(session, [user_id], open_introductions=False))[user_id]
    place_reason = partners.no_place(places, settings)
    # Expire anything whose time is up before showing it (server time decides, not only the sweep).
    for introduction in await _open_introductions(session, user_id):
        await settle(session, introduction, settings, now)
    offers = {
        introduction.format: (introduction, response)
        for introduction, response in await session.execute(
            select(Introduction, Participant.response)
            .join(Participant, Participant.introduction_id == Introduction.id)
            .where(Participant.user_id == user_id, Introduction.state == "offered")
        )
    }
    formats: list[FormatStateOut] = []
    for format in ("partner", "circle"):
        request = requests.get(format)
        room: RoomSummaryOut | None = None
        summary: IntroductionSummaryOut | None = None
        nobody_fits, suggestions = False, []
        mine = rooms.get(format, [])
        room = mine[0] if mine else None
        if request is not None:
            current = "paused" if request.state == "paused" else "waiting"
        elif mine:
            current = "matched"
        else:
            current = "idle"
        if format in offers:
            introduction, response = offers[format]
            summary = IntroductionSummaryOut(
                id=introduction.id, format=format, expires_at=introduction.expires_at, my_response=response
            )
        elif (
            current == "waiting"
            and available
            and ready
            and not await _anyone_waiting_fits(session, redis, user_id, format, now)
        ):
            nobody_fits = True
            suggestions = _suggestions(format, chosen, preferences.scope if preferences else "world")
        circles_full = len(mine) + int(format in offers) >= settings.circle_limit
        backup = False
        if format == "circle" and request is not None:
            from heloyu.modules.introductions.circles import backup_candidates

            backup = bool(await backup_candidates(session, [user_id], settings, now))
        formats.append(
            FormatStateOut(
                format=format,
                chosen=format in chosen,
                exchange_only=bool(format == "circle" and preferences and preferences.exchange_only),
                backup_available=backup,
                state=current,
                paused_reason=request.paused_reason if request is not None and current == "paused" else None,
                waiting_since=request.waiting_since if request is not None and current != "matched" else None,
                nobody_fits=nobody_fits,
                suggestions=suggestions,
                introduction=summary,
                room=room,
                rooms=mine,
                room_for_another=place_reason is None if format == "partner" else not circles_full,
                at_cap=place_reason == "partners_full" if format == "partner" else circles_full,
            )
        )
    return MatchingOut(
        circle_limit=settings.circle_limit,
        partner_limit=settings.partner_limit,
        partner_cap=settings.partner_cap,
        available=available,
        ready=ready,
        formats=formats,
    )


async def room_summaries(session: AsyncSession, user_id: uuid.UUID) -> dict[str, list[RoomSummaryOut]]:
    """The person's current rooms by format. Partners not on a break come first, then the ones on a break
    (CIR-10), each oldest first. Only this person's own partnerships: nothing about anyone else's. A partner
    who is restricted or leaving Heloyu is not shown, and neither is their break (as in the room itself)."""
    other = aliased(RoomMember)
    other_user = aliased(User)
    rows = await session.execute(
        select(
            RoomMember.room_id,
            RoomMember.kind,
            RoomMember.joined_at,
            RoomMember.on_break_at.is_not(None),
            func.bool_or(other.on_break_at.is_not(None) & (other_user.status == AccountStatus.ACTIVE)),
        )
        .outerjoin(
            other,
            (other.room_id == RoomMember.room_id) & (other.user_id != user_id) & other.left_at.is_(None),
        )
        .outerjoin(other_user, other_user.id == other.user_id)
        .where(RoomMember.user_id == user_id, RoomMember.left_at.is_(None))
        .group_by(RoomMember.room_id, RoomMember.kind, RoomMember.joined_at, RoomMember.on_break_at)
    )
    found: dict[str, list[RoomSummaryOut]] = {}
    for room_id, kind, joined, mine, theirs in rows.all():
        partner = kind == "partner"
        found.setdefault(kind, []).append(
            RoomSummaryOut(
                id=room_id,
                kind=kind,
                joined_at=joined,
                on_break=partner and bool(mine),
                partner_on_break=partner and bool(theirs),
            )
        )
    for items in found.values():
        items.sort(key=lambda item: (item.on_break or item.partner_on_break, item.joined_at, item.id))
    return found


async def _anyone_waiting_fits(
    session: AsyncSession, redis: Redis, user_id: uuid.UUID, format: str, now: datetime
) -> bool:
    """A cached empty answer can be stale: the cache keys on the person's own inputs, so it can't know
    that someone who fits just started waiting. "Nobody fits" is said only after a fresh look."""
    if await search.ranked_for(session, redis, user_id, format, now, pool="waiting"):
        return True
    return bool(await search.ranked_for(session, redis, user_id, format, now, pool="waiting", fresh=True))


def _suggestions(format: str, chosen: set[str], scope: str) -> list[Suggestion]:
    """Honest choices when nobody fits yet: only ones that could actually change something."""
    found: list[Suggestion] = []
    if scope != "world":
        found.append("widen_scope")
    if ({"partner", "circle"} - {format}) - chosen:
        found.append("other_format")
    found.append("language_waitlist")
    return found


async def introduction_out(
    session: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    introduction_id: uuid.UUID,
    now: datetime | None = None,
) -> IntroductionOut:
    """The introduction as `user_id` sees it (404 for anyone else). The other people appear with only
    what their own visibility choices allow a match to see."""
    now = now or utcnow()
    introduction, participants = await _load(session, introduction_id, user_id)
    await settle(session, introduction, settings, now)
    me = next(participant for participant in participants if participant.user_id == user_id)
    relationships = Relationships(session)
    people: list[PersonOut] = []
    for participant in participants:
        if participant.user_id == user_id:
            continue
        owner = await session.get(User, participant.user_id)
        if (
            owner is None or owner.status != AccountStatus.ACTIVE
        ):  # restricted or leaving: hidden, as in rooms
            continue
        # Open introduction or shared room: "match" (or "close"). After an ending or a block: nobody.
        relationship = await relationships.relationship(owner.id, user_id)
        if relationship == "none" or await relationships.blocked(owner.id, user_id):
            continue
        viewer = await session.get(User, user_id)
        people.append(
            await profile_view.seen_by(
                session, owner, relationship, blocked=False, locale=viewer.language if viewer else None
            )
        )
    room_id = None
    if introduction.state == "accepted":
        room_id = introduction.room_id or await session.scalar(
            select(Room.id).where(Room.introduction_id == introduction.id)
        )
    facts = await _facts(session, introduction, me, people, room_id, now)
    forming = introduction.format == "circle" and introduction.room_id is None
    circle_members = None
    if introduction.room_id is not None:
        circle_members = await session.scalar(
            select(func.count())
            .select_from(RoomMember)
            .where(RoomMember.room_id == introduction.room_id, RoomMember.left_at.is_(None))
        )
    codes: list[str] = []
    immediate = False
    if introduction.circle_kind and facts:
        target = await session.scalar(
            select(UserLanguage.language_id).where(UserLanguage.is_active, UserLanguage.user_id == user_id)
        )
        codes = list(
            await session.scalars(
                select(Language.code)
                .where(Language.id.in_([introduction.language_id, introduction.second_language_id]))
                .order_by(Language.id != target)
            )
        )
        if introduction.circle_kind == "same_language":
            immediate = not await session.scalar(
                select(Language.id)
                .join(UserLanguage, UserLanguage.language_id == Language.id)
                .where(
                    UserLanguage.user_id == user_id,
                    UserLanguage.role == "spoken",
                    Language.id != target,
                    Language.matching_status == "open",
                )
            )
    return IntroductionOut(
        circle_kind=introduction.circle_kind,
        circle_languages=codes,
        immediate_backup=immediate,
        id=introduction.id,
        format=introduction.format,
        state=introduction.state,
        my_response=me.response,
        created_at=introduction.created_at,
        expires_at=introduction.expires_at,
        facts=facts,
        people=people,
        room_id=room_id,
        said_yes=sum(p.response == "accepted" for p in participants) if forming else None,
        size=len(participants),
        seat=introduction.room_id is not None,
        circle_members=circle_members,
    )


async def _still_member(session: AsyncSession, room_id: uuid.UUID | None, user_id: uuid.UUID) -> bool:
    if room_id is None:
        return False
    found = await session.scalar(
        select(RoomMember.user_id)
        .join(Room, Room.id == RoomMember.room_id)
        .where(
            RoomMember.room_id == room_id,
            RoomMember.user_id == user_id,
            RoomMember.left_at.is_(None),
            Room.closed_at.is_(None),
        )
    )
    return found is not None


async def _facts(
    session: AsyncSession,
    introduction: Introduction,
    me: Participant,
    people: list[PersonOut],
    room_id: uuid.UUID | None,
    now: datetime,
) -> list[FactOut]:
    """Why they were introduced (CIR-09): recomputed from current data on every read, and only while the
    viewer may still see the others. A stored reason is never permanent authorisation: after a decline,
    an expiry, a block, a departure or an ended partnership there is nothing to explain any more."""
    if me.response == "declined":
        return []
    if introduction.state == "offered":
        if not me.open:
            return []
    elif introduction.state == "accepted":
        if not await _still_member(session, room_id, me.user_id):
            return []
    else:
        return []
    if introduction.format == "circle":
        return [FactOut(kind="exchange" if introduction.second_language_id else "same_language", value=None)]
    if len(people) != 1:  # the other person is no longer someone the viewer may see
        return []
    other = people[0].user_id  # `people` holds only active accounts the viewer may see
    loaded = await matching.load_people(session, [me.user_id, other], now)
    if me.user_id not in loaded or other not in loaded:
        return []
    return [
        FactOut(kind=fact.kind, value=fact.value) for fact in shared_facts(loaded[me.user_id], loaded[other])
    ]


async def photo_of(
    session: AsyncSession, viewer_id: uuid.UUID, introduction_id: uuid.UUID, owner_id: uuid.UUID
) -> MediaObject:
    """Another participant's photo, only through an open (or accepted) introduction both are in, and only
    if the owner's photo tier lets a match see it. 404 in every other case, so nothing is revealed."""
    introduction, participants = await _load(session, introduction_id, viewer_id)
    if owner_id == viewer_id or owner_id not in {participant.user_id for participant in participants}:
        raise not_found("photo")
    if introduction.state not in ("offered", "accepted"):
        raise not_found("photo")
    owner = await session.get(User, owner_id)
    if owner is None or owner.status != AccountStatus.ACTIVE:  # restricted or leaving: hidden, as in rooms
        raise not_found("photo")
    relationships = Relationships(session)
    relationship = await relationships.relationship(owner_id, viewer_id)
    tiers = await profile_view.tiers(session, owner_id)
    if not photo_visible(tiers, relationship, blocked=await relationships.blocked(owner_id, viewer_id)):
        raise not_found("photo")
    photo = await media.current_photo(session, owner_id)
    if photo is None:
        raise not_found("photo")
    return photo
