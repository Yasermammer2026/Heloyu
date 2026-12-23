"""How many partners a person has, and whose partner place each partnership holds (CIR-10, ADR 0010).

A partnership is *on a break* while either of its two people is on a break from it; otherwise it is
*active*. A new partner introduction (offer and final yes) needs both:

- fewer active partnerships than the normal limit (`partner_limit`, 1), and
- fewer partnerships in total than the cap (`partner_cap`, 5): active ones, ones on a break, and an open
  partner introduction.

The final yes checks only the cap: the limit was checked at the offer, and an introduction that was open
when a break ended stays valid (rule 5). Counts always come from the real rows, never from the flag.

`room_members.holds_place` backs this in the database: a partial unique index allows one partnership per
person to hold their place. `recompute_places` sets it for everyone affected by any change, so it never
drifts: an active partnership that holds a person's place keeps it, otherwise their earliest active one
gets it, and none of the others holds it.

Locks, in one order everywhere: introduction, match requests (user id order), people (`lock_people`, key
order), rooms. A person lock is a transaction advisory lock keyed by their id. It is not the `users` row,
because deletion locks that row before ending introductions, and ordinary profile writes update it.
"""

import uuid
from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy import and_, exists, func, select, true, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.expression import Exists

from heloyu.core.config import Settings
from heloyu.modules.introductions.models import IntroductionParticipant as Participant
from heloyu.modules.rooms.models import RoomMember


def lock_key(user_id: uuid.UUID) -> int:
    """A signed 64-bit key from the id (nothing else here uses advisory locks). Locks are taken in key
    order, so even a collision can't deadlock; it would only make two people wait for each other."""
    return int.from_bytes(user_id.bytes[:8], "big", signed=True)


async def lock_people(session: AsyncSession, ids: Collection[uuid.UUID]) -> None:
    """Serialises every change to these people's partnerships until the transaction ends."""
    for key in sorted({lock_key(user_id) for user_id in ids}):
        await session.execute(select(func.pg_advisory_xact_lock(key)))


@dataclass(frozen=True)
class Partnership:
    room_id: uuid.UUID
    on_break: bool
    holds_place: bool = False


@dataclass(frozen=True)
class Counts:
    active: int
    total: int  # every partnership plus an open partner introduction


def _on_break() -> Exists:
    other = aliased(RoomMember)
    return exists(
        select(other.user_id).where(
            other.room_id == RoomMember.room_id, other.left_at.is_(None), other.on_break_at.is_not(None)
        )
    )


async def partnerships(
    session: AsyncSession, ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, list[Partnership]]:
    """Each person's current partnerships, oldest first."""
    found: dict[uuid.UUID, list[Partnership]] = {user_id: [] for user_id in ids}
    rows = await session.execute(
        select(RoomMember.user_id, RoomMember.room_id, _on_break().label("on_break"), RoomMember.holds_place)
        .where(RoomMember.user_id.in_(ids), RoomMember.kind == "partner", RoomMember.left_at.is_(None))
        .order_by(RoomMember.user_id, RoomMember.joined_at, RoomMember.room_id)
    )
    for user_id, room_id, on_break, holds in rows.all():
        found[user_id].append(Partnership(room_id=room_id, on_break=bool(on_break), holds_place=holds))
    return found


async def counts(
    session: AsyncSession, ids: Collection[uuid.UUID], *, open_introductions: bool = True
) -> dict[uuid.UUID, Counts]:
    held = await partnerships(session, ids)
    pending: dict[uuid.UUID, int] = dict.fromkeys(ids, 0)
    if open_introductions:
        for (user_id,) in await session.execute(
            select(Participant.user_id).where(
                Participant.user_id.in_(ids), Participant.open, Participant.format == "partner"
            )
        ):
            pending[user_id] += 1
    return {
        user_id: Counts(
            active=sum(not item.on_break for item in held[user_id]),
            total=len(held[user_id]) + pending[user_id],
        )
        for user_id in ids
    }


def no_place(found: Counts, settings: Settings, *, final: bool = False) -> str | None:
    """Why this person may not get another partner: `partners_full` (the cap) or `partner_active` (the
    normal limit; not checked at the final yes). None when they may."""
    if found.total >= settings.partner_cap:
        return "partners_full"
    if not final and found.active >= settings.partner_limit:
        return "partner_active"
    return None


async def without_place(
    session: AsyncSession, ids: Collection[uuid.UUID], settings: Settings
) -> dict[uuid.UUID, str]:
    return {
        user_id: reason
        for user_id, found in (await counts(session, ids)).items()
        if (reason := no_place(found, settings)) is not None
    }


async def recompute_places(session: AsyncSession, ids: Collection[uuid.UUID]) -> None:
    """For each person: the active partnership that already holds their place keeps it (someone who
    returns from a break after filling the place with someone new doesn't take it back); otherwise their
    earliest active partnership gets it; every other one doesn't. Clears first and then sets, so the
    unique index never sees two at once."""
    held = await partnerships(session, ids)
    for user_id in sorted(held):
        active = [item for item in held[user_id] if not item.on_break]
        keeper = next((item.room_id for item in active if item.holds_place), None) or next(
            (item.room_id for item in active), None
        )
        mine = and_(RoomMember.user_id == user_id, RoomMember.kind == "partner", RoomMember.left_at.is_(None))
        await session.execute(
            update(RoomMember)
            .where(mine, RoomMember.holds_place, RoomMember.room_id != keeper if keeper else true())
            .values(holds_place=False)
        )
        if keeper is not None:
            await session.execute(
                update(RoomMember)
                .where(mine, RoomMember.room_id == keeper, RoomMember.holds_place.is_(False))
                .values(holds_place=True)
            )
    await session.flush()
