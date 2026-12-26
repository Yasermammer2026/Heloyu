"""The matching overview and the pause switches for staff (brief 4.7: aggregates only).

Counts of people from 1 to 4 are hidden (None): a small group could point at someone. Fictional development
people, and anything that includes them, are left out. Nothing here names or links to a person."""

import uuid
from datetime import UTC, datetime, timedelta
from statistics import median, quantiles

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import ColumnElement, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from heloyu.core.config import Settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import User
from heloyu.modules.admin.schemas import (
    AiUsageOut,
    CirclesOut,
    FormatQueueOut,
    GroupCountOut,
    MatchingOverviewOut,
    SwitchIn,
    SwitchOut,
)
from heloyu.modules.audit.service import record
from heloyu.modules.enrichment.models import ProfileEnrichment
from heloyu.modules.introductions.models import Introduction, IntroductionParticipant, MatchRequest
from heloyu.modules.rooms.models import Room, RoomMember
from heloyu.modules.staff.models import StaffMember
from heloyu.modules.switches.models import SWITCHES, FeatureSwitch

SMALL = 5  # counts of people below this (and above 0) are hidden


def shown(count: int) -> int | None:
    """A count of people as staff may see it: 0, or at least five, else hidden."""
    return count if count == 0 or count >= SMALL else None


def _real(user_id_column: InstrumentedAttribute[uuid.UUID]) -> ColumnElement[bool]:
    """The row belongs to a real (not fictional) account."""
    return select(User.id).where(User.id == user_id_column, User.is_fictional.is_(False)).exists()


def _no_fictional_participant() -> ColumnElement[bool]:
    fictional = (
        select(IntroductionParticipant.introduction_id)
        .join(User, User.id == IntroductionParticipant.user_id)
        .where(IntroductionParticipant.introduction_id == Introduction.id, User.is_fictional.is_(True))
    )
    return ~exists(fictional)


async def _queue(session: AsyncSession, format: str, now: datetime) -> FormatQueueOut:
    rows = await session.execute(
        select(MatchRequest.state, MatchRequest.waiting_since).where(
            MatchRequest.format == format,
            MatchRequest.state.in_(("waiting", "paused")),
            _real(MatchRequest.user_id),
        )
    )
    waiting: list[float] = []
    paused = 0
    for state, since in rows.all():
        if state == "waiting":
            waiting.append((now - since).total_seconds() / 3600)
        else:
            paused += 1
    enough = len(waiting) >= SMALL
    return FormatQueueOut(
        format=format,
        waiting=shown(len(waiting)),
        paused=shown(paused),
        median_wait_hours=round(median(waiting), 1) if enough else None,
        p90_wait_hours=round(quantiles(waiting, n=10)[-1], 1) if enough else None,
    )


async def _introductions(session: AsyncSession, since: datetime) -> list[GroupCountOut]:
    rows = await session.execute(
        select(Introduction.format, Introduction.state, func.count())
        .where(Introduction.created_at >= since, _no_fictional_participant())
        .group_by(Introduction.format, Introduction.state)
        .order_by(Introduction.format, Introduction.state)
    )
    return [
        GroupCountOut(key=f"{format}.{state}", count=shown(int(count))) for format, state, count in rows.all()
    ]


async def _rooms(session: AsyncSession) -> tuple[int | None, int | None, CirclesOut]:
    fictional_member = exists(
        select(RoomMember.room_id)
        .join(User, User.id == RoomMember.user_id)
        .where(RoomMember.room_id == Room.id, RoomMember.left_at.is_(None), User.is_fictional.is_(True))
    )
    members = (
        select(func.count())
        .where(RoomMember.room_id == Room.id, RoomMember.left_at.is_(None))
        .correlate(Room)
        .scalar_subquery()
    )
    on_break = exists(
        select(RoomMember.room_id).where(
            RoomMember.room_id == Room.id, RoomMember.left_at.is_(None), RoomMember.on_break_at.is_not(None)
        )
    )
    rows = (
        await session.execute(
            select(Room.kind, Room.capacity, members, on_break).where(
                Room.closed_at.is_(None), ~fictional_member
            )
        )
    ).all()
    partners = sum(1 for kind, _, _, _ in rows if kind == "partner")
    resting = sum(1 for kind, _, _, paused in rows if kind == "partner" and paused)
    circles = [(int(capacity), int(count)) for kind, capacity, count, _ in rows if kind == "circle"]
    seated = sum(count for _, count in circles)
    return (
        shown(partners),
        shown(resting),
        CirclesOut(
            open=shown(len(circles)),
            full=shown(sum(1 for capacity, count in circles if count >= capacity)),
            seats_filled=shown(seated),
            # Capacity is no count of people, but with the seats filled it would give the filled count away.
            seats_total=sum(capacity for capacity, _ in circles) if shown(seated) is not None else None,
        ),
    )


async def _redis_int(redis: Redis, key: str) -> int | None:
    try:
        value = await redis.get(key)
    except RedisError:
        return None
    return int(value) if value is not None else 0


async def _ai(session: AsyncSession, redis: Redis, settings: Settings, paused: bool) -> AiUsageOut:
    day = datetime.now(UTC).strftime("%Y%m%d")
    rows = await session.execute(
        select(ProfileEnrichment.state, func.count())
        .where(_real(ProfileEnrichment.user_id))
        .group_by(ProfileEnrichment.state)
        .order_by(ProfileEnrichment.state)
    )
    return AiUsageOut(
        provider=settings.ai_profile_provider,
        paused=paused,
        calls_today=await _redis_int(redis, f"ai_profile:calls:{day}"),
        daily_cap=settings.ai_profile_daily_calls,
        questions_today=await _redis_int(redis, f"ai_profile:questions:{day}"),
        questions_cap=settings.ai_questions_daily_calls,
        pages_today=await _redis_int(redis, f"ai_profile:pages:{day}"),
        pages_cap=settings.ai_pages_daily_calls,
        errors_today=await _redis_int(redis, f"ai_profile:errors:{day}"),
        tokens_in_today=await _redis_int(redis, f"ai_profile:tokens_in:{day}"),
        tokens_out_today=await _redis_int(redis, f"ai_profile:tokens_out:{day}"),
        by_state=[GroupCountOut(key=str(state), count=shown(int(count))) for state, count in rows.all()],
    )


async def switches(session: AsyncSession) -> list[SwitchOut]:
    rows = {row.name: row for row in await session.scalars(select(FeatureSwitch))}
    return [
        SwitchOut(
            name=name,
            paused=rows[name].paused if name in rows else False,
            updated_at=rows[name].updated_at if name in rows else None,
        )
        for name in SWITCHES
    ]


async def overview(session: AsyncSession, redis: Redis, settings: Settings) -> MatchingOverviewOut:
    now = utcnow()
    current = await switches(session)
    paused = {switch.name: switch.paused for switch in current}
    partners_open, partners_on_break, circles = await _rooms(session)
    return MatchingOverviewOut(
        generated_at=now,
        matching_enabled=settings.matching_on,
        queue=[await _queue(session, format, now) for format in ("partner", "circle")],
        introductions_7d=await _introductions(session, now - timedelta(days=7)),
        partners_open=partners_open,
        partners_on_break=partners_on_break,
        circles=circles,
        ai=await _ai(session, redis, settings, paused["ai_profile"]),
        switches=current,
    )


async def set_switch(session: AsyncSession, name: str, data: SwitchIn, actor: StaffMember) -> list[SwitchOut]:
    """Pauses or resumes matching or AI help for everyone, at once and audited. Saying the same twice is a
    no-op that is still recorded, so the log shows who confirmed what."""
    row = await session.get(FeatureSwitch, name, with_for_update=True)
    before = bool(row and row.paused)
    if row is None:
        row = FeatureSwitch(name=name, paused=data.paused, changed_by=actor.id)
        session.add(row)
    else:
        row.paused, row.changed_by = data.paused, actor.id
    record(
        session,
        "switch.changed",
        actor_type="staff",
        actor_id=actor.id,
        subject_type="feature_switch",
        details={"name": name, "from": before, "to": data.paused, "reason": data.reason},
    )
    await session.commit()
    return await switches(session)
