"""Current partnerships, including breaks, counted under ordered person locks.

Locks, in one order everywhere: introduction, match requests (user id order), people (`lock_people`, key
order), rooms. A person lock is a transaction advisory lock keyed by their id. It is not the `users` row,
because deletion locks that row before ending introductions, and ordinary profile writes update it.
"""

import uuid
from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy import exists, func, select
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
        select(RoomMember.user_id, RoomMember.room_id, _on_break().label("on_break"))
        .where(RoomMember.user_id.in_(ids), RoomMember.kind == "partner", RoomMember.left_at.is_(None))
        .order_by(RoomMember.user_id, RoomMember.joined_at, RoomMember.room_id)
    )
    for user_id, room_id, on_break in rows.all():
        found[user_id].append(Partnership(room_id=room_id, on_break=bool(on_break)))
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
