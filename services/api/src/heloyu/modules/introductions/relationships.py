"""Who a viewer is to a profile's owner, from real data (brief §2.3), for `profiles.visibility`.

- self: the owner.
- close: the owner granted this viewer Close access, and they still share an active room.
- match: an open introduction between them, or an active room they share (partner or circle).
- none: anyone else, including people whose introduction ended or who left the room.

A block either way overrides everything (`blocked`). Nothing here is cached: a block, an ending or a
revoked grant takes effect on the very next read.
"""

import uuid

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from heloyu.modules.introductions.models import Introduction
from heloyu.modules.introductions.models import IntroductionParticipant as Participant
from heloyu.modules.profiles.visibility import Relationship
from heloyu.modules.rooms.models import CloseGrant, Room, RoomMember
from heloyu.modules.safety.policies import is_blocked


async def share_room(session: AsyncSession, a: uuid.UUID, b: uuid.UUID) -> uuid.UUID | None:
    """The active room both are members of, if any."""
    mine, theirs = aliased(RoomMember), aliased(RoomMember)
    return await session.scalar(
        select(mine.room_id)
        .join(theirs, theirs.room_id == mine.room_id)
        .join(Room, Room.id == mine.room_id)
        .where(
            mine.user_id == a,
            theirs.user_id == b,
            mine.left_at.is_(None),
            theirs.left_at.is_(None),
            Room.closed_at.is_(None),
        )
        .order_by(mine.room_id)
        .limit(1)
    )


async def open_introduction(session: AsyncSession, a: uuid.UUID, b: uuid.UUID) -> uuid.UUID | None:
    mine, theirs = aliased(Participant), aliased(Participant)
    return await session.scalar(
        select(mine.introduction_id)
        .join(theirs, theirs.introduction_id == mine.introduction_id)
        .join(Introduction, Introduction.id == mine.introduction_id)
        .where(
            mine.user_id == a,
            theirs.user_id == b,
            Introduction.state == "offered",
            Introduction.format == "partner",  # a forming circle shows nobody until it opens
            mine.open,
            theirs.open,
        )
        .limit(1)
    )


class Relationships:
    """The real `RelationshipProvider` (replaces Phase 3's `NoRelationshipsYet`)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def relationship(self, owner: uuid.UUID, viewer: uuid.UUID) -> Relationship:
        if owner == viewer:
            return "self"
        if await share_room(self.session, owner, viewer) is not None:
            granted = await self.session.scalar(
                select(
                    exists().where(
                        CloseGrant.owner_id == owner,
                        CloseGrant.viewer_id == viewer,
                        CloseGrant.revoked_at.is_(None),
                    )
                )
            )
            return "close" if granted else "match"
        if await open_introduction(self.session, owner, viewer) is not None:
            return "match"
        return "none"

    async def blocked(self, owner: uuid.UUID, viewer: uuid.UUID) -> bool:
        return owner != viewer and await is_blocked(self.session, owner, viewer)
