"""A partner break, «استراحة» (CIR-10, ADR 0010 and 0012).

Each person starts and ends only their own break from one partnership. The partnership and the room stay,
and the partner sees the break. While either of them is on a break, the partnership counts toward neither
person's limit, so each may ask to meet someone new. Nothing starts by itself. Ending a break always
works and nobody loses a partnership. Someone who is then back at the limit (or at the cap) has their
waiting partner request closed, so the app never offers a search that can't succeed; an introduction
already open stays valid. A break is not `matching_paused`, nor the pause on a request, nor mute.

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
) -> None:
    """Start or end your own break from this partnership. Idempotent. 404 for anyone not in the room;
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
    if on_break == (mine.on_break_at is not None):
        return  # the same again: nothing changes
    mine.on_break_at = utcnow() if on_break else None
    record(
        session,
        "partnership.break_started" if on_break else "partnership.break_ended",
        actor_type="user",
        actor_id=user_id,
        subject_type="room",
        subject_id=room_id,
    )
    await session.flush()
    await partners.recompute_places(session, members)
    if not on_break:  # back at the limit or the cap: no search that cannot succeed (an open one stays)
        found = await partners.counts(session, members, open_introductions=False)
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
