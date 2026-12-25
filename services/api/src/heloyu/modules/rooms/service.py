"""Rooms (4.6; CIR-01 to CIR-05, ACC-10, SAF-02): the persistent private space two partners or a circle
share after everyone said yes.

Only current members can read a room or anything in it; everyone else, former members included, gets
404 for all of it (photos too). People appear exactly as each one's visibility choices allow. Mute is
private. Leaving ends access at once: leaving a partner room ends the partnership. Close is granted
per person, only to someone you share a room with, and the visibility policy honours it at once.

There are no messages yet (Phase 5): the room shows the hellos, an opening question and an honest line
that messages come next. The tables are ready for messages to point at `rooms.id`.
"""

import hashlib
import json
import uuid
from functools import lru_cache
from pathlib import Path

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import invalid, not_found
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.audit.service import record
from heloyu.modules.introductions import service as introductions
from heloyu.modules.introductions.relationships import Relationships
from heloyu.modules.languages.models import Language
from heloyu.modules.languages.service import language_outs
from heloyu.modules.matching import cache
from heloyu.modules.media import service as media
from heloyu.modules.media.models import MediaObject
from heloyu.modules.profiles import me as profile_view
from heloyu.modules.profiles.models import Preferences, UserLanguage, UserSettings
from heloyu.modules.profiles.schemas import PersonOut
from heloyu.modules.profiles.visibility import photo_visible
from heloyu.modules.rooms.context import shared_contexts
from heloyu.modules.rooms.models import CloseGrant, Room, RoomMember
from heloyu.modules.rooms.schemas import (
    LearningOut,
    OpeningQuestionOut,
    RoomContextOut,
    RoomListItemOut,
    RoomMemberOut,
    RoomOut,
)

# A copy of the curated `content/opening-questions.json` (the API image is built from services/api only);
# a unit test keeps the two identical.
CONTENT = Path(__file__).with_name("opening_questions.json")


@lru_cache
def opening_questions() -> list[dict[str, str]]:
    data = json.loads(CONTENT.read_text(encoding="utf-8"))
    questions: list[dict[str, str]] = data["questions"]
    return questions


def opening_question(room_id: uuid.UUID, locale: str) -> OpeningQuestionOut:
    """The same question for everyone in a room, in each one's own language (EN or AR)."""
    questions = opening_questions()
    index = int(hashlib.sha256(room_id.bytes).hexdigest(), 16) % len(questions)
    question = questions[index]
    return OpeningQuestionOut(id=question["id"], text=question.get(locale) or question["en"])


async def _membership(
    session: AsyncSession, room_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[Room, RoomMember]:
    """The room and the viewer's current membership. 404 for everyone else, former members included."""
    room = await session.get(Room, room_id)
    member = await session.get(RoomMember, (room_id, user_id))
    if room is None or room.closed_at is not None or member is None or member.left_at is not None:
        raise not_found("room")
    return room, member


def _shown(owner: User, viewer_id: uuid.UUID) -> bool:
    """Others appear only while their account is active: someone restricted, or leaving Heloyu, is not
    shown to the room (and can't open it: the routes need an active account)."""
    return owner.id == viewer_id or owner.status == AccountStatus.ACTIVE


async def _active(session: AsyncSession, room_id: uuid.UUID) -> list[RoomMember]:
    return list(
        await session.scalars(
            select(RoomMember)
            .where(RoomMember.room_id == room_id, RoomMember.left_at.is_(None))
            .order_by(RoomMember.joined_at, RoomMember.user_id)
        )
    )


async def _learning(session: AsyncSession, user_id: uuid.UUID) -> LearningOut | None:
    row = await session.execute(
        select(Language.code, UserLanguage.level)
        .join(Language, Language.id == UserLanguage.language_id)
        .where(UserLanguage.user_id == user_id, UserLanguage.is_active)
    )
    found = row.first()
    return LearningOut(code=found[0], level=found[1]) if found else None


async def _shows_time(session: AsyncSession, user_id: uuid.UUID) -> bool:
    row = await session.get(UserSettings, user_id)
    return bool(row and row.share_local_time)


async def shared_context(session: AsyncSession, viewer_id: uuid.UUID, room_id: uuid.UUID) -> RoomContextOut:
    """What a room's members share (CIR-09), for later features: they ask for this and never query
    profiles themselves. 404 unless the viewer is a current member; see `rooms/context.py`."""
    room, _ = await _membership(session, room_id, viewer_id)
    return (await shared_contexts(session, viewer_id, [room]))[room.id]


async def room_out(session: AsyncSession, user_id: uuid.UUID, room_id: uuid.UUID, locale: str) -> RoomOut:
    room, mine = await _membership(session, room_id, user_id)
    relationships = Relationships(session)
    granted = set(
        await session.scalars(
            select(CloseGrant.viewer_id).where(
                CloseGrant.owner_id == user_id, CloseGrant.revoked_at.is_(None)
            )
        )
    )
    i_show_time = await _shows_time(session, user_id)
    partner_ready = False
    members: list[RoomMemberOut] = []
    for member in await _active(session, room_id):
        owner = await session.get(User, member.user_id)
        if owner is None or not _shown(owner, user_id):
            continue
        partner_ready |= owner.id != user_id and member.ready_at is not None
        relationship = await relationships.relationship(owner.id, user_id)
        blocked = await relationships.blocked(owner.id, user_id)
        person = await profile_view.seen_by(session, owner, relationship, blocked=blocked, locale=locale)
        zone = None
        if i_show_time and await _shows_time(session, owner.id) and owner.id != user_id:
            preferences = await session.get(Preferences, owner.id)
            zone = preferences.timezone if preferences else None
        members.append(
            RoomMemberOut(
                me=owner.id == user_id,
                person=person,
                learning=await _learning(session, owner.id),
                close=owner.id in granted,
                time_zone=zone,
                on_break=room.kind == "partner" and member.on_break_at is not None,
            )
        )
    language = await session.get(Language, room.language_id)
    if language is None:  # pragma: no cover - a restricted foreign key
        raise not_found("room")
    second = await session.get(Language, room.second_language_id) if room.second_language_id else None
    translations = {}
    missing = None
    if second:
        targets = {m.learning.code for m in members if m.learning}
        for code in (language.code, second.code):
            translations[code] = opening_question(room.id, code).text
            if code not in targets:
                missing = second.code if code == language.code else language.code
    return RoomOut(
        circle_kind=room.circle_kind,
        second_language=(await language_outs(session, [second], locale))[0] if second else None,
        opening_translations=translations,
        missing_language=missing,
        id=room.id,
        kind=room.kind,
        language=(await language_outs(session, [language], locale))[0],
        member_count=len(members),
        capacity=room.capacity,
        ready=mine.ready_at is not None,
        partner_ready=partner_ready,
        members=members,
        opening_question=opening_question(room.id, locale),
        muted=mine.muted_at is not None,
        on_break=room.kind == "partner" and mine.on_break_at is not None,
        partner_on_break=any(member.on_break and not member.me for member in members),
        created_at=room.created_at,
        joined_at=mine.joined_at,
        context=(await shared_contexts(session, user_id, [room]))[room.id],
    )


async def rooms_of(session: AsyncSession, user_id: uuid.UUID) -> list[RoomListItemOut]:
    """Talk (brief §5.3 screen 11): the person's current rooms, partners first (the ones on a break after
    the others, CIR-10), then circles."""
    rows = list(
        await session.execute(
            select(Room, RoomMember)
            .join(RoomMember, RoomMember.room_id == Room.id)
            .where(RoomMember.user_id == user_id, RoomMember.left_at.is_(None), Room.closed_at.is_(None))
            .order_by(Room.kind.desc(), Room.created_at)
        )
    )
    relationships = Relationships(session)
    contexts = await shared_contexts(session, user_id, [room for room, _ in rows])
    items: list[RoomListItemOut] = []
    for room, mine in rows:
        others: list[PersonOut] = []
        partner_on_break = False
        for member in await _active(session, room.id):
            if member.user_id == user_id:
                continue
            owner = await session.get(User, member.user_id)
            if owner is None or not _shown(owner, user_id):
                continue
            partner_on_break |= room.kind == "partner" and member.on_break_at is not None
            relationship = await relationships.relationship(owner.id, user_id)
            blocked = await relationships.blocked(owner.id, user_id)
            others.append(await profile_view.seen_by(session, owner, relationship, blocked=blocked))
        items.append(
            RoomListItemOut(
                id=room.id,
                kind=room.kind,
                member_count=len(others) + 1,
                others=others,
                muted=mine.muted_at is not None,
                on_break=room.kind == "partner" and mine.on_break_at is not None,
                partner_on_break=partner_on_break,
                created_at=room.created_at,
                context=contexts[room.id],
            )
        )
    items.sort(key=lambda item: (item.kind != "partner", item.on_break or item.partner_on_break))
    return items


async def set_muted(session: AsyncSession, user_id: uuid.UUID, room_id: uuid.UUID, muted: bool) -> None:
    """Private: nobody else learns that a room is muted."""
    _, mine = await _membership(session, room_id, user_id)
    if muted and mine.muted_at is None:
        mine.muted_at = utcnow()
    elif not muted:
        mine.muted_at = None
    await session.flush()


async def leave(session: AsyncSession, redis: Redis, user_id: uuid.UUID, room_id: uuid.UUID) -> None:
    """Leave ends access at once. A partner room ends the partnership for both; a circle carries on."""
    room, _ = await _membership(session, room_id, user_id)
    now = utcnow()
    if room.kind == "partner":
        await introductions.end_partnership(session, redis, user_id, now, room_id=room_id)
        return
    locked = await session.get(RoomMember, (room_id, user_id), with_for_update=True)
    if locked is None or locked.left_at is not None:  # pragma: no cover - checked just above
        return
    locked.left_at, locked.left_reason = now, "left"
    record(session, "room.left", actor_type="user", actor_id=user_id, subject_type="room", subject_id=room_id)
    await session.flush()
    if not await _active(session, room_id):  # the last one out closes it; otherwise it refills (ADR 0011)
        await introductions.close_room(session, room_id, "left", now)
    await cache.forget(redis, user_id)
    await session.flush()


async def set_close(
    session: AsyncSession, owner_id: uuid.UUID, room_id: uuid.UUID, viewer_id: uuid.UUID, close: bool
) -> None:
    """Grant or remove Close for one person you share this room with (ACC-10, DEC-02)."""
    await _membership(session, room_id, owner_id)
    target = await session.get(RoomMember, (room_id, viewer_id))
    if viewer_id == owner_id:
        raise invalid({"user_id": ["self"]}, "You can't do this to yourself.")
    if (
        target is None
        or target.left_at is not None
        or await Relationships(session).blocked(owner_id, viewer_id)
    ):
        raise not_found("person")
    active = await session.scalar(
        select(CloseGrant)
        .where(
            CloseGrant.owner_id == owner_id,
            CloseGrant.viewer_id == viewer_id,
            CloseGrant.revoked_at.is_(None),
        )
        .with_for_update()
    )
    now = utcnow()
    if close and active is None:
        session.add(CloseGrant(owner_id=owner_id, viewer_id=viewer_id, granted_at=now))
    elif not close and active is not None:
        active.revoked_at = func.greatest(now, active.granted_at)
    await session.flush()


async def photo_of(
    session: AsyncSession, viewer_id: uuid.UUID, room_id: uuid.UUID, owner_id: uuid.UUID
) -> MediaObject:
    await _membership(session, room_id, viewer_id)
    member = await session.get(RoomMember, (room_id, owner_id))
    owner = await session.get(User, owner_id)
    if owner_id == viewer_id or member is None or member.left_at is not None or owner is None:
        raise not_found("photo")
    if not _shown(owner, viewer_id):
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
