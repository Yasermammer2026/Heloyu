"""A partner break, «استراحة» (CIR-10, ADR 0010 and 0012).

One signal never reserves a place. Recheck both at the second signal.
A lost place reverses who waits without exposing a reason.

Locks follow the one order (`introductions/partners.py`): match requests, people, then the room's rows.
"""

import uuid

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.config import Settings
from heloyu.core.errors import conflict, not_found
from heloyu.infrastructure.models import utcnow
from heloyu.modules.audit.service import record
from heloyu.modules.introductions import partners
from heloyu.modules.introductions.models import MatchRequest
from heloyu.modules.matching import cache
from heloyu.modules.rooms.models import Room, RoomMember


async def set_break(
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    user_id: uuid.UUID,
    room_id: uuid.UUID,
    on_break: bool,
    *,
    withdraw: bool = False,
) -> None:
    """Start a break or change readiness from this partnership. Idempotent. 404 for anyone not in the room;
    a circle has no breaks (409 `not_a_partnership`)."""
    room = await session.get(Room, room_id)
    member = await session.get(RoomMember, (room_id, user_id))
    if room is None or room.closed_at is not None or member is None or member.left_at is not None:
        raise not_found("room")
    if room.kind != "partner":
        raise conflict("not_a_partnership", "Only a partnership can take a break.")
    members = list(
        await session.scalars(
            select(RoomMember.user_id).where(RoomMember.room_id == room_id, RoomMember.left_at.is_(None))
        )
    )
    requests = {
        request.user_id: request
        for request in await session.scalars(
            select(MatchRequest)
            .where(
                MatchRequest.user_id.in_(members),
                MatchRequest.format == "partner",
                MatchRequest.state.in_(("waiting", "paused")),
            )
            .order_by(MatchRequest.user_id)
            .with_for_update()
        )
    }
    await partners.lock_people(session, members)
    mine = await session.get(RoomMember, (room_id, user_id), with_for_update=True, populate_existing=True)
    if mine is None or mine.left_at is not None:  # ended while waiting for the locks
        raise not_found("room")
    other = await session.scalar(
        select(RoomMember)
        .where(RoomMember.room_id == room_id, RoomMember.user_id != user_id, RoomMember.left_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if other is None:
        raise not_found("room")
    resumed = False
    if withdraw:
        if mine.ready_at is None:
            return
        mine.ready_at = None
        action = "withdrawn"
    elif on_break:
        if mine.on_break_at is not None:
            return
        mine.on_break_at = utcnow()
        mine.ready_at = other.ready_at = None
        action = "started"
    else:
        if mine.ready_at is not None or (mine.on_break_at is None and other.ready_at is None):
            return
        places = await partners.counts(session, members)
        reason = partners.no_place(places[user_id], settings)
        if reason:
            raise conflict(
                reason,
                "Answer your introduction first."
                if reason == "answer_introduction"
                else "You have reached your active partner limit.",
            )
        if other.ready_at and not partners.no_place(places[other.user_id], settings):
            mine.ready_at = other.ready_at = None
            mine.on_break_at = other.on_break_at = None
            resumed = True
            action = "ended"
        else:
            other.ready_at = None
            mine.ready_at = utcnow()
            action = "ready"
    record(
        session,
        "partnership.break_" + action,
        actor_type="user",
        actor_id=user_id,
        subject_type="room",
        subject_id=room_id,
    )
    await session.flush()
    if resumed:
        found = await partners.counts(session, members)
        # A request started while we waited for the people locks was committed before we got them
        # (`start` holds the person's lock until its commit). Its row comes after the people locks in
        # the order, so never wait for it: the only holder can be an offer waiting on our locks, and
        # that offer counts the places again and refuses.
        for request in await session.scalars(
            select(MatchRequest)
            .where(
                MatchRequest.user_id.in_(members),
                MatchRequest.format == "partner",
                MatchRequest.state.in_(("waiting", "paused")),
                MatchRequest.id.not_in([request.id for request in requests.values()]),
            )
            .with_for_update(skip_locked=True)
        ):
            requests[request.user_id] = request
        for person, request in requests.items():
            if partners.no_place(found[person], settings) is not None:
                request.state, request.paused_reason = "cancelled", None
        await session.flush()
    await cache.forget(redis, *members)
