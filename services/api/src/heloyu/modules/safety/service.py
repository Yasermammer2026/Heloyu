"""Blocking, reporting, moderation cases, restrictions, appeals and support (SAF-02, SAF-03)."""

import uuid
from datetime import datetime

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import AppError, invalid, not_found
from heloyu.infrastructure.models import utcnow
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.audit.service import ActorType, record
from heloyu.modules.introductions import service as introductions
from heloyu.modules.introductions.models import IntroductionParticipant
from heloyu.modules.profiles.models import Profile
from heloyu.modules.rooms.models import RoomMember
from heloyu.modules.safety import policies
from heloyu.modules.safety.models import (
    Appeal,
    AppealStatus,
    Block,
    CaseEvent,
    CaseStatus,
    ModerationCase,
    Report,
    ReportCategory,
    Restriction,
    Severity,
    SupportRequest,
)
from heloyu.modules.safety.schemas import (
    AppealOut,
    BlockedPersonOut,
    MyReportOut,
    MyRestrictionOut,
    ReportIn,
    RestrictionOut,
    SupportIn,
    SupportOut,
    report_status,
)

BLOCKS = Limit("block", 60, 3600)
REPORTS = Limit("report", 10, 3600)
SUPPORT = Limit("support_request", 5, 3600)


def conflict(code: str, message: str) -> AppError:
    return AppError(409, code, message)


async def _person(session: AsyncSession, viewer: User, user_id: uuid.UUID) -> User:
    """Someone the viewer may act on: an existing, not deleted account other than their own."""
    if user_id == viewer.id:
        raise invalid({"user_id": ["self"]}, "You can't do this to yourself.")
    person = await session.get(User, user_id)
    if person is None or person.status == AccountStatus.DELETED:
        raise not_found("person")
    return person


async def _place(session: AsyncSession, reporter: User, subject: User, data: ReportIn) -> str | None:
    """Checks where the report says they met, and returns the hello to keep as evidence, if any. A room
    or introduction both are or were in; anything else is 404, so nothing about it is revealed."""
    if data.context == "profile":
        if data.room_id or data.introduction_id:
            raise invalid({"context": ["place_needs_context"]})
        return None
    if data.context == "room" and data.room_id is None:
        raise invalid({"room_id": ["required"]})
    if data.context == "introduction" and data.introduction_id is None:
        raise invalid({"introduction_id": ["required"]})
    if data.context == "hello" and data.room_id is None and data.introduction_id is None:
        raise invalid({"room_id": ["required"]})
    both = {reporter.id, subject.id}
    if data.room_id is not None:
        members = set(
            await session.scalars(select(RoomMember.user_id).where(RoomMember.room_id == data.room_id))
        )
        if not both <= members:
            raise not_found("room")
    if data.introduction_id is not None:
        people = set(
            await session.scalars(
                select(IntroductionParticipant.user_id).where(
                    IntroductionParticipant.introduction_id == data.introduction_id
                )
            )
        )
        if not both <= people:
            raise not_found("introduction")
    if data.context != "hello":
        return None
    profile = await session.get(Profile, subject.id)
    return profile.hello if profile else None


# --- blocks ---------------------------------------------------------------------------------------
async def block(session: AsyncSession, redis: Redis, blocker: User, user_id: uuid.UUID) -> None:
    await enforce(redis, BLOCKS, str(blocker.id))
    person = await _person(session, blocker, user_id)
    if await session.get(Block, (blocker.id, person.id)) is not None:
        return  # already blocked: nothing changes, nothing is recorded twice
    session.add(Block(blocker_id=blocker.id, blocked_id=person.id))
    # In this same transaction (brief §2.4): open introductions cancelled, a shared partnership ended,
    # Close access withdrawn both ways, never introduced again. Unblocking restores none of it.
    await introductions.after_block(session, redis, blocker.id, person.id)
    record(
        session,
        "safety.blocked",
        actor_type="user",
        actor_id=blocker.id,
        subject_type="user",
        subject_id=person.id,
    )


async def unblock(session: AsyncSession, blocker: User, user_id: uuid.UUID) -> None:
    existing = await session.get(Block, (blocker.id, user_id))
    if existing is None:
        return
    await session.delete(existing)
    record(
        session,
        "safety.unblocked",
        actor_type="user",
        actor_id=blocker.id,
        subject_type="user",
        subject_id=user_id,
    )


async def blocked_people(session: AsyncSession, blocker: User) -> list[BlockedPersonOut]:
    rows = await session.execute(
        select(Block.blocked_id, Profile.display_name, Block.created_at)
        .outerjoin(Profile, Profile.user_id == Block.blocked_id)
        .where(Block.blocker_id == blocker.id)
        .order_by(Block.created_at.desc())
    )
    return [
        BlockedPersonOut(user_id=user_id, display_name=name, blocked_at=at)
        for user_id, name, at in rows.all()
    ]


# --- reports and cases ----------------------------------------------------------------------------
async def _active_case(session: AsyncSession, subject_id: uuid.UUID) -> ModerationCase | None:
    return await session.scalar(
        select(ModerationCase).where(
            ModerationCase.subject_id == subject_id,
            ModerationCase.status.in_([CaseStatus.OPEN, CaseStatus.IN_REVIEW]),
        )
    )


def _event(
    case: ModerationCase,
    kind: str,
    *,
    actor_type: ActorType,
    actor_id: uuid.UUID | None = None,
    from_status: str | None = None,
    to_status: str | None = None,
    note: str | None = None,
) -> CaseEvent:
    return CaseEvent(
        case_id=case.id,
        kind=kind,
        actor_type=actor_type,
        actor_id=actor_id,
        from_status=from_status,
        to_status=to_status,
        note=note,
    )


async def report(session: AsyncSession, redis: Redis, reporter: User, data: ReportIn) -> MyReportOut:
    await enforce(redis, REPORTS, str(reporter.id))
    subject = await _person(session, reporter, data.user_id)
    hello = await _place(session, reporter, subject, data)
    severity = policies.severity_of(data.category)
    case = await _active_case(session, subject.id)
    if case is None:
        case = ModerationCase(
            id=uuid.uuid4(), subject_id=subject.id, status=CaseStatus.OPEN, severity=severity
        )
        session.add(case)
        await session.flush()
        session.add(_event(case, "opened", actor_type="system", to_status=CaseStatus.OPEN))
    else:
        case.severity = policies.higher(Severity(case.severity), severity)
    import json

    from heloyu.modules.introductions.relationships import Relationships
    from heloyu.modules.profiles.page import public_page

    relationships = Relationships(session)
    viewed = await public_page(
        session,
        subject,
        reporter.language,
        await relationships.relationship(subject.id, reporter.id),
        await relationships.blocked(subject.id, reporter.id),
    )
    entry = Report(
        page_snapshot=json.dumps(viewed, ensure_ascii=False) if viewed else None,
        id=uuid.uuid4(),
        reporter_id=reporter.id,
        subject_id=subject.id,
        case_id=case.id,
        category=data.category,
        details=data.details or None,
        context=data.context,
        room_id=data.room_id,
        introduction_id=data.introduction_id,
        hello_snapshot=hello,
    )
    session.add(entry)
    # The case history names the report, never the reporter.
    session.add(_event(case, "report_added", actor_type="system", note=f"report {entry.id}: {data.category}"))
    record(
        session,
        "safety.reported",
        actor_type="user",
        actor_id=reporter.id,
        subject_type="moderation_case",
        subject_id=case.id,
        details={"category": data.category, "severity": case.severity, "context": data.context},
    )
    if data.also_block:
        await block(session, redis, reporter, subject.id)
    await session.flush()
    return MyReportOut(
        id=entry.id,
        category=data.category,
        created_at=utcnow(),
        status=report_status(CaseStatus(case.status)),
    )


async def my_reports(session: AsyncSession, reporter: User) -> list[MyReportOut]:
    rows = await session.execute(
        select(Report.id, Report.category, Report.created_at, ModerationCase.status)
        .join(ModerationCase, ModerationCase.id == Report.case_id)
        .where(Report.reporter_id == reporter.id)
        .order_by(Report.created_at.desc())
    )
    return [
        MyReportOut(
            id=id_, category=ReportCategory(category), created_at=at, status=report_status(CaseStatus(st))
        )
        for id_, category, at, st in rows.all()
    ]


async def move_case(
    session: AsyncSession,
    case: ModerationCase,
    target: CaseStatus,
    *,
    actor_id: uuid.UUID | None,
    resolution: str | None = None,
) -> None:
    """A human decision moving a case along its state machine; every move is recorded twice
    (case history and audit log)."""
    current = CaseStatus(case.status)
    if not policies.can_move(current, target):
        raise conflict("invalid_transition", f"A case can't go from {current} to {target}.")
    if target == CaseStatus.IN_REVIEW and current == CaseStatus.CLOSED and case.subject_id is not None:
        other = await _active_case(session, case.subject_id)
        if other is not None:
            raise conflict("case_already_active", "This person already has a case under review.")
    case.status = target
    case.closed_at = utcnow() if target == CaseStatus.CLOSED else None
    if resolution is not None:
        case.resolution = resolution
    session.add(
        _event(
            case,
            "status_changed",
            actor_type="staff",
            actor_id=actor_id,
            from_status=current,
            to_status=target,
            note=resolution,
        )
    )
    record(
        session,
        "safety.case_moved",
        actor_type="staff",
        actor_id=actor_id,
        subject_type="moderation_case",
        subject_id=case.id,
        details={"from": current, "to": target},
    )
    await session.flush()


# --- restrictions ---------------------------------------------------------------------------------
async def active_restriction(session: AsyncSession, user_id: uuid.UUID) -> Restriction | None:
    return await session.scalar(
        select(Restriction).where(Restriction.user_id == user_id, Restriction.lifted_at.is_(None))
    )


async def restrict(
    session: AsyncSession,
    user: User,
    *,
    reason: ReportCategory,
    message: str | None,
    ends_at: datetime | None,
    staff_id: uuid.UUID | None,
    case: ModerationCase | None = None,
) -> Restriction:
    """Suspends the account at once: every product route refuses it from the next request (the status is
    read on each request). The person can still sign in to see why, appeal and contact support."""
    if user.status in (AccountStatus.DELETED, AccountStatus.RESTRICTED):
        raise conflict("cannot_restrict", "This account can't be restricted now.")
    restriction = Restriction(
        id=uuid.uuid4(),
        user_id=user.id,
        case_id=case.id if case else None,
        reason=reason,
        message=message,
        previous_status=user.status,
        ends_at=ends_at,
        created_by=staff_id,
    )
    session.add(restriction)
    user.status = AccountStatus.RESTRICTED
    # Open introductions end (the others keep their place) and their requests stop; lifting the
    # restriction restores neither: they ask again. Rooms stay, unreachable while restricted.
    await introductions.withdraw(session, None, user.id)
    if case is not None:
        session.add(_event(case, "restriction_applied", actor_type="staff", actor_id=staff_id, note=reason))
    record(
        session,
        "safety.restricted",
        actor_type="staff",
        actor_id=staff_id,
        subject_type="user",
        subject_id=user.id,
        details={"reason": reason, "ends_at": ends_at.isoformat() if ends_at else None},
    )
    await session.flush()
    return restriction


async def lift(
    session: AsyncSession, restriction: Restriction, *, why: str, staff_id: uuid.UUID | None = None
) -> None:
    """Ends a restriction and gives back the status the account had (never a broader one)."""
    if restriction.lifted_at is not None:
        return
    restriction.lifted_at = utcnow()
    restriction.lifted_by = staff_id
    restriction.lift_reason = why
    user = await session.get(User, restriction.user_id)
    if user is not None and user.status == AccountStatus.RESTRICTED:
        user.status = restriction.previous_status
    record(
        session,
        "safety.restriction_lifted",
        actor_type="staff" if staff_id else "system",
        actor_id=staff_id,
        subject_type="user",
        subject_id=restriction.user_id,
        details={"why": why},
    )
    await session.flush()


async def expire_if_due(session: AsyncSession, user: User) -> Restriction | None:
    """The active restriction, lifting it first if its end has passed."""
    restriction = await active_restriction(session, user.id)
    if restriction is not None and restriction.ends_at is not None and restriction.ends_at <= utcnow():
        await lift(session, restriction, why="expired")
        return None
    return restriction


async def my_restriction(session: AsyncSession, user: User) -> MyRestrictionOut:
    restriction = await expire_if_due(session, user)
    if restriction is None:
        return MyRestrictionOut(restriction=None)
    appeal = await session.scalar(select(Appeal).where(Appeal.restriction_id == restriction.id))
    return MyRestrictionOut(
        restriction=RestrictionOut(
            reason=ReportCategory(restriction.reason),
            message=restriction.message,
            starts_at=restriction.starts_at,
            ends_at=restriction.ends_at,
            appeal=AppealOut(
                status=AppealStatus(appeal.status),
                created_at=appeal.created_at,
                decided_at=appeal.decided_at,
                decision_note=appeal.decision_note,
            )
            if appeal
            else None,
        )
    )


async def appeal(session: AsyncSession, user: User, message: str) -> MyRestrictionOut:
    restriction = await expire_if_due(session, user)
    if restriction is None:
        raise conflict("not_restricted", "There is nothing to appeal.")
    if await session.scalar(select(Appeal.id).where(Appeal.restriction_id == restriction.id)) is not None:
        raise conflict("already_appealed", "You've already appealed this. We'll reply here.")
    session.add(Appeal(user_id=user.id, restriction_id=restriction.id, message=message))
    record(
        session,
        "safety.appealed",
        actor_type="user",
        actor_id=user.id,
        subject_type="restriction",
        subject_id=restriction.id,
    )
    await session.flush()
    return await my_restriction(session, user)


async def decide_appeal(
    session: AsyncSession, entry: Appeal, *, overturn: bool, staff_id: uuid.UUID | None, note: str | None
) -> None:
    if entry.status != AppealStatus.SUBMITTED:
        raise conflict("already_decided", "This appeal has already been decided.")
    entry.status = AppealStatus.OVERTURNED if overturn else AppealStatus.UPHELD
    entry.decided_at = utcnow()
    entry.decided_by = staff_id
    entry.decision_note = note
    record(
        session,
        "safety.appeal_decided",
        actor_type="staff",
        actor_id=staff_id,
        subject_type="appeal",
        subject_id=entry.id,
        details={"overturned": overturn},
    )
    if overturn:
        restriction = await session.get(Restriction, entry.restriction_id)
        if restriction is not None:
            await lift(session, restriction, why="appeal", staff_id=staff_id)
    await session.flush()


# --- support --------------------------------------------------------------------------------------
async def ask_support(session: AsyncSession, redis: Redis, user: User, data: SupportIn) -> SupportOut:
    await enforce(redis, SUPPORT, str(user.id))
    entry = SupportRequest(
        id=uuid.uuid4(), user_id=user.id, topic=data.topic, message=data.message, language=user.language
    )
    session.add(entry)
    record(
        session,
        "support.requested",
        actor_type="user",
        actor_id=user.id,
        subject_type="support_request",
        subject_id=entry.id,
        details={"topic": data.topic},
    )
    await session.flush()
    await session.refresh(entry)
    return SupportOut.model_validate(entry, from_attributes=True)


async def my_support(session: AsyncSession, user: User) -> list[SupportOut]:
    rows = await session.scalars(
        select(SupportRequest)
        .where(SupportRequest.user_id == user.id)
        .order_by(SupportRequest.created_at.desc())
    )
    return [SupportOut.model_validate(row, from_attributes=True) for row in rows]
