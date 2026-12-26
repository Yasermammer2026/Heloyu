"""What staff can see and do (ADM-01 to ADM-03), each permission's slice of the approved RBAC matrix.
Decisions go through the same service functions the product uses (safety, universities), so the rules
and the audit trail are the same whoever acts. Nothing here reads date of birth, gender, profile lines
or photos."""

import json
import logging
import uuid
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import InstrumentedAttribute

from heloyu.core.errors import AppError, conflict, invalid, not_found
from heloyu.infrastructure.db import Base
from heloyu.infrastructure.email import OutgoingEmail
from heloyu.infrastructure.models import utcnow
from heloyu.integrations.auth_provider.gotrue import (
    AuthProviderError,
    AuthProviderUnavailableError,
    GoTrueClient,
)
from heloyu.modules.accounts.models import AccountStatus, ConsentRecord, User
from heloyu.modules.admin.schemas import (
    AdminAccountOut,
    AdminRestrictionOut,
    AppealAdminOut,
    AppealDecisionIn,
    AuditEventOut,
    CaseDetailOut,
    CaseEventOut,
    CaseMoveIn,
    CaseReportOut,
    CaseSummaryOut,
    CountOut,
    InviteAdminOut,
    InviteIn,
    LanguageAdminOut,
    LanguageUpdateIn,
    RestrictIn,
    StatsOut,
    SupportAdminOut,
    SupportUpdateIn,
    UniversityAdminOut,
    UniversityIn,
    UniversityUpdateIn,
)
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.audit.service import record
from heloyu.modules.auth import emails
from heloyu.modules.languages.models import Language, LanguageName, MatchingStatus, WaitlistEntry
from heloyu.modules.safety import service as safety
from heloyu.modules.safety.models import (
    Appeal,
    AppealStatus,
    CaseEvent,
    CaseStatus,
    ModerationCase,
    Report,
    ReportCategory,
    Restriction,
    Severity,
    SupportRequest,
    SupportStatus,
)
from heloyu.modules.staff.models import StaffMember
from heloyu.modules.universities import ops as universities_ops
from heloyu.modules.universities.models import (
    InviteAttribution,
    University,
    UniversityDomain,
    UniversityInvite,
    UniversityMembership,
    UniversityStatus,
)

logger = logging.getLogger(__name__)

ACTIVE_CASE = (CaseStatus.OPEN, CaseStatus.IN_REVIEW)
Mailer = Callable[[OutgoingEmail], None]


def _staff_record(
    session: AsyncSession,
    action: str,
    actor: StaffMember,
    *,
    subject_type: str,
    subject_id: uuid.UUID,
    details: dict[str, Any] | None = None,
) -> None:
    record(
        session,
        action,
        actor_type="staff",
        actor_id=actor.id,
        subject_type=subject_type,
        subject_id=subject_id,
        details=details,
    )


# --- overview (every role) ------------------------------------------------------------------------
async def _counts(
    session: AsyncSession, column: InstrumentedAttribute[str], *where: ColumnElement[bool]
) -> list[CountOut]:
    rows = await session.execute(select(column, func.count()).where(*where).group_by(column))
    return [CountOut(key=str(key), count=int(count)) for key, count in rows.all()]


async def _scalar_count(session: AsyncSession, model: type[Base], *where: ColumnElement[bool]) -> int:
    return int(await session.scalar(select(func.count()).select_from(model).where(*where)) or 0)


async def stats(session: AsyncSession) -> StatsOut:
    now = utcnow()
    waitlist_rows = await session.execute(
        select(Language.code, func.count(func.distinct(WaitlistEntry.user_id)))
        .join(Language, Language.id == WaitlistEntry.language_id)
        .group_by(Language.code)
        .order_by(func.count(func.distinct(WaitlistEntry.user_id)).desc(), Language.code)
        .limit(10)
    )
    return StatsOut(
        accounts=await _counts(session, User.status, User.is_fictional.is_(False)),
        open_cases=await _scalar_count(session, ModerationCase, ModerationCase.status.in_(ACTIVE_CASE)),
        urgent_cases=await _scalar_count(
            session,
            ModerationCase,
            ModerationCase.status.in_(ACTIVE_CASE),
            ModerationCase.severity == Severity.URGENT,
        ),
        appeals_waiting=await _scalar_count(session, Appeal, Appeal.status == AppealStatus.SUBMITTED),
        support_open=await _scalar_count(
            session, SupportRequest, SupportRequest.status == SupportStatus.OPEN
        ),
        waitlist=[CountOut(key=code, count=int(count)) for code, count in waitlist_rows.all()],
        universities_active=await _scalar_count(
            session, University, University.status == UniversityStatus.ACTIVE
        ),
        memberships_active=await _scalar_count(
            session,
            UniversityMembership,
            UniversityMembership.revoked_at.is_(None),
            UniversityMembership.expires_at > now,
        ),
    )


# --- accounts (support, moderators) ---------------------------------------------------------------
async def _restriction_out(
    session: AsyncSession, restriction: Restriction | None
) -> AdminRestrictionOut | None:
    if restriction is None:
        return None
    appeal = await session.scalar(select(Appeal).where(Appeal.restriction_id == restriction.id))
    return AdminRestrictionOut(
        id=restriction.id,
        reason=ReportCategory(restriction.reason),
        message=restriction.message,
        starts_at=restriction.starts_at,
        ends_at=restriction.ends_at,
        appeal=AppealStatus(appeal.status).value if appeal else None,
    )


async def account_out(session: AsyncSession, provider: GoTrueClient, user: User) -> AdminAccountOut:
    email: str | None = None
    if user.status != AccountStatus.DELETED and not user.is_fictional:
        try:
            email = (await provider.get_user(str(user.auth_subject))).email
        except (AuthProviderError, AuthProviderUnavailableError) as error:
            logger.warning("Contact address unavailable for an account: %s", error)
    return AdminAccountOut(
        id=user.id,
        email=email,
        status=user.status,
        language=user.language,
        fictional=user.is_fictional,
        created_at=user.created_at,
        onboarded_at=user.onboarded_at,
        restriction=await _restriction_out(session, await safety.active_restriction(session, user.id)),
        active_cases=await _scalar_count(
            session,
            ModerationCase,
            ModerationCase.subject_id == user.id,
            ModerationCase.status.in_(ACTIVE_CASE),
        ),
    )


async def find_account(
    session: AsyncSession, provider: GoTrueClient, *, email: str | None, account_id: uuid.UUID | None
) -> AdminAccountOut:
    """Exact lookups only (an id or a whole address): staff can't browse or list people."""
    user: User | None = None
    if account_id is not None:
        user = await session.get(User, account_id)
    elif email:
        try:
            found = await provider.find_user_by_email(email)
        except AuthProviderUnavailableError as error:
            raise AppError(
                503, "auth_unavailable", "Account lookup is unavailable. Try again soon."
            ) from error
        if found is not None:
            user = await session.scalar(select(User).where(User.auth_subject == uuid.UUID(found.id)))
    else:
        raise invalid({"q": ["required"]}, "Enter an account id or an e-mail address.")
    if user is None:
        raise not_found("account")
    return await account_out(session, provider, user)


# --- safety (moderators) --------------------------------------------------------------------------
async def _report_counts(session: AsyncSession, case_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not case_ids:
        return {}
    rows = await session.execute(
        select(Report.case_id, func.count()).where(Report.case_id.in_(case_ids)).group_by(Report.case_id)
    )
    return {case_id: int(count) for case_id, count in rows.all()}


def _case_summary(case: ModerationCase, reports: int) -> CaseSummaryOut:
    return CaseSummaryOut(
        id=case.id,
        subject_id=case.subject_id,
        status=CaseStatus(case.status),
        severity=case.severity,
        reports=reports,
        opened_at=case.opened_at,
        updated_at=case.updated_at,
    )


_SEVERITY_ORDER = {Severity.URGENT: 0, Severity.HIGH: 1, Severity.MEDIUM: 2, Severity.LOW: 3}


async def cases(session: AsyncSession, status: CaseStatus | None) -> list[CaseSummaryOut]:
    """The queue: the most severe first, then the oldest."""
    query = select(ModerationCase).where(
        ModerationCase.status == status if status else ModerationCase.status.in_(ACTIVE_CASE)
    )
    rows = list(await session.scalars(query.order_by(ModerationCase.opened_at).limit(200)))
    rows.sort(key=lambda case: _SEVERITY_ORDER.get(Severity(case.severity), 9))
    counts = await _report_counts(session, [case.id for case in rows])
    return [_case_summary(case, counts.get(case.id, 0)) for case in rows]


async def _case(session: AsyncSession, case_id: uuid.UUID) -> ModerationCase:
    case = await session.get(ModerationCase, case_id)
    if case is None:
        raise not_found("case")
    return case


async def case_detail(session: AsyncSession, case_id: uuid.UUID) -> CaseDetailOut:
    case = await _case(session, case_id)
    reports = list(
        await session.scalars(select(Report).where(Report.case_id == case.id).order_by(Report.created_at))
    )
    events = await session.scalars(
        select(CaseEvent).where(CaseEvent.case_id == case.id).order_by(CaseEvent.created_at)
    )
    subject = await session.get(User, case.subject_id) if case.subject_id else None
    restriction = await safety.active_restriction(session, subject.id) if subject else None
    return CaseDetailOut(
        **_case_summary(case, len(reports)).model_dump(),
        resolution=case.resolution,
        reports_list=[
            CaseReportOut(
                category=ReportCategory(report.category),
                context=report.context,
                details=report.details,
                hello=report.hello_snapshot,
                page=json.loads(report.page_snapshot) if report.page_snapshot else None,
                created_at=report.created_at,
            )
            for report in reports
        ],
        events=[
            CaseEventOut(
                kind=event.kind,
                from_status=event.from_status,
                to_status=event.to_status,
                actor_type=event.actor_type,
                note=event.note,
                created_at=event.created_at,
            )
            for event in events
        ],
        subject_status=subject.status if subject else None,
        subject_restriction=await _restriction_out(session, restriction),
    )


async def move_case(
    session: AsyncSession, case_id: uuid.UUID, data: CaseMoveIn, actor: StaffMember
) -> CaseDetailOut:
    case = await _case(session, case_id)
    if data.to == CaseStatus.IN_REVIEW and case.assigned_to is None:
        case.assigned_to = actor.id
    await safety.move_case(session, case, data.to, actor_id=actor.id, resolution=data.resolution)
    await session.commit()
    return await case_detail(session, case_id)


async def restrict(
    session: AsyncSession, provider: GoTrueClient, user_id: uuid.UUID, data: RestrictIn, actor: StaffMember
) -> AdminAccountOut:
    user = await session.get(User, user_id)
    if user is None:
        raise not_found("account")
    case = await _case(session, data.case_id) if data.case_id else None
    if case is not None and case.subject_id != user.id:
        raise conflict("case_mismatch", "That case is about someone else.")
    await safety.restrict(
        session,
        user,
        reason=data.reason,
        message=data.message.strip() if data.message else None,
        ends_at=utcnow() + timedelta(days=data.days) if data.days else None,
        staff_id=actor.id,
        case=case,
    )
    await session.commit()
    return await account_out(session, provider, user)


async def lift(
    session: AsyncSession, provider: GoTrueClient, restriction_id: uuid.UUID, actor: StaffMember
) -> AdminAccountOut:
    restriction = await session.get(Restriction, restriction_id)
    if restriction is None:
        raise not_found("restriction")
    if restriction.lifted_at is not None:
        raise conflict("already_lifted", "This restriction has already ended.")
    await safety.lift(session, restriction, why="staff", staff_id=actor.id)
    await session.commit()
    user = await session.get(User, restriction.user_id)
    assert user is not None  # noqa: S101 - restrictions cascade with their account
    return await account_out(session, provider, user)


async def appeals(
    session: AsyncSession, actor: StaffMember, status: AppealStatus | None
) -> list[AppealAdminOut]:
    rows = await session.execute(
        select(Appeal, Restriction)
        .join(Restriction, Restriction.id == Appeal.restriction_id)
        .where(Appeal.status == (status or AppealStatus.SUBMITTED))
        .order_by(Appeal.created_at)
        .limit(200)
    )
    return [
        AppealAdminOut(
            id=appeal.id,
            user_id=restriction.user_id,
            restriction_id=restriction.id,
            reason=ReportCategory(restriction.reason),
            message=appeal.message,
            status=AppealStatus(appeal.status).value,
            created_at=appeal.created_at,
            restricted_by_you=restriction.created_by == actor.id,
        )
        for appeal, restriction in rows.all()
    ]


async def decide_appeal(
    session: AsyncSession, appeal_id: uuid.UUID, data: AppealDecisionIn, actor: StaffMember
) -> None:
    appeal = await session.get(Appeal, appeal_id)
    if appeal is None:
        raise not_found("appeal")
    restriction = await session.get(Restriction, appeal.restriction_id)
    assert restriction is not None  # noqa: S101 - appeals cascade with their restriction
    if restriction.created_by == actor.id:
        # The person is told a different person reads their appeal (mobile copy, SAF-03).
        raise conflict("same_reviewer", "Someone other than the person who restricted the account decides.")
    await safety.decide_appeal(
        session, appeal, overturn=data.outcome == "overturned", staff_id=actor.id, note=data.note
    )
    await session.commit()


# --- support ---------------------------------------------------------------------------------------
def _support_out(row: SupportRequest) -> SupportAdminOut:
    return SupportAdminOut(
        id=row.id,
        user_id=row.user_id,
        topic=row.topic,
        message=row.message,
        status=SupportStatus(row.status),
        language=row.language,
        created_at=row.created_at,
    )


async def support_requests(session: AsyncSession, status: SupportStatus | None) -> list[SupportAdminOut]:
    rows = await session.scalars(
        select(SupportRequest)
        .where(SupportRequest.status == (status or SupportStatus.OPEN))
        .order_by(SupportRequest.created_at)
        .limit(200)
    )
    return [_support_out(row) for row in rows]


async def update_support(
    session: AsyncSession, request_id: uuid.UUID, data: SupportUpdateIn, actor: StaffMember
) -> SupportAdminOut:
    row = await session.get(SupportRequest, request_id)
    if row is None:
        raise not_found("support request")
    previous = row.status
    row.status = data.status
    _staff_record(
        session,
        "support.updated",
        actor,
        subject_type="support_request",
        subject_id=row.id,
        details={"from": previous, "to": data.status.value},
    )
    await session.commit()
    return _support_out(row)


# --- catalogue (operations) ------------------------------------------------------------------------
async def _english_names(session: AsyncSession, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, str]:
    rows = await session.execute(
        select(LanguageName.language_id, LanguageName.name).where(
            LanguageName.language_id.in_(ids), LanguageName.is_primary, LanguageName.locale == "en"
        )
    )
    return dict(rows.all())


async def languages(session: AsyncSession) -> list[LanguageAdminOut]:
    rows = list(await session.scalars(select(Language).order_by(Language.code)))
    names = await _english_names(session, [language.id for language in rows])
    waiting = dict(
        (
            await session.execute(
                select(WaitlistEntry.language_id, func.count(func.distinct(WaitlistEntry.user_id))).group_by(
                    WaitlistEntry.language_id
                )
            )
        ).all()
    )
    told = dict(
        (
            await session.execute(
                select(WaitlistEntry.language_id, func.count(func.distinct(WaitlistEntry.user_id)))
                .where(WaitlistEntry.notified_at.is_not(None))
                .group_by(WaitlistEntry.language_id)
            )
        ).all()
    )
    return [
        LanguageAdminOut(
            code=language.code,
            name=names.get(language.id, language.native_name),
            native_name=language.native_name,
            matching_status=MatchingStatus(language.matching_status),
            waiting=int(waiting.get(language.id, 0)),
            told=int(told.get(language.id, 0)),
        )
        for language in rows
    ]


async def update_language(
    session: AsyncSession, code: str, data: LanguageUpdateIn, actor: StaffMember
) -> tuple[LanguageAdminOut, uuid.UUID | None]:
    """Returns the language, and its id when it has just opened (its waiting list is then told)."""
    language = await session.scalar(select(Language).where(Language.code == code))
    if language is None:
        raise not_found("language")
    previous = MatchingStatus(language.matching_status)
    language.matching_status = data.matching_status
    opened = previous != MatchingStatus.OPEN and data.matching_status == MatchingStatus.OPEN
    if previous != data.matching_status:
        _staff_record(
            session,
            "language.status_changed",
            actor,
            subject_type="language",
            subject_id=language.id,
            details={"code": language.code, "from": previous.value, "to": data.matching_status.value},
        )
    await session.commit()
    out = next(row for row in await languages(session) if row.code == code)
    return out, language.id if opened else None


async def notify_waitlist(
    sessionmaker: async_sessionmaker[AsyncSession],
    provider: GoTrueClient,
    send_email: Mailer,
    language_id: uuid.UUID,
) -> int:
    """Tells each person waiting (with their contact consent still given) that the language opened, once,
    in their app language. Safe to run again: told entries are skipped."""
    told = 0
    async with sessionmaker() as session:
        language = await session.get(Language, language_id)
        if language is None or language.matching_status != MatchingStatus.OPEN:
            return 0
        rows = await session.execute(
            select(WaitlistEntry, User)
            .join(User, User.id == WaitlistEntry.user_id)
            .join(ConsentRecord, ConsentRecord.id == WaitlistEntry.consent_id)
            .where(
                WaitlistEntry.language_id == language_id,
                WaitlistEntry.notified_at.is_(None),
                ConsentRecord.revoked_at.is_(None),
                User.status.in_((AccountStatus.ACTIVE, AccountStatus.ONBOARDING)),
                User.is_fictional.is_(False),
            )
        )
        by_user: dict[uuid.UUID, tuple[User, list[WaitlistEntry]]] = {}
        for entry, user in rows.all():
            by_user.setdefault(user.id, (user, []))[1].append(entry)
        names = {
            row.locale: row.name
            for row in await session.scalars(
                select(LanguageName).where(LanguageName.language_id == language_id, LanguageName.is_primary)
            )
        }
        now = utcnow()
        for user, entries in by_user.values():
            try:
                email = (await provider.get_user(str(user.auth_subject))).email
            except (AuthProviderError, AuthProviderUnavailableError) as error:
                logger.warning("Waiting-list notice not sent: %s", error)
                continue  # left untold: the next run tries again
            if email:
                name = names.get(user.language) or names.get("en") or language.native_name
                send_email(emails.render("language_open", email, user.language, name=name))
                told += 1
            for entry in entries:
                entry.notified_at = now
        record(
            session,
            "language.waitlist_told",
            actor_type="system",
            subject_type="language",
            subject_id=language_id,
            details={"people": told},
        )
        await session.commit()
    return told


def _domain_ok(domain: str) -> bool:
    parts = domain.split(".")
    return len(parts) >= 2 and all(part and len(part) <= 63 for part in parts) and len(domain) <= 253


async def universities(session: AsyncSession) -> list[UniversityAdminOut]:
    rows = list(await session.scalars(select(University).order_by(University.name)))
    ids = [row.id for row in rows]
    domains: dict[uuid.UUID, list[str]] = {}
    for domain in await session.scalars(
        select(UniversityDomain).where(UniversityDomain.university_id.in_(ids))
    ):
        domains.setdefault(domain.university_id, []).append(domain.domain)
    invites: dict[uuid.UUID, list[UniversityInvite]] = {}
    for invite in await session.scalars(
        select(UniversityInvite)
        .where(UniversityInvite.university_id.in_(ids))
        .order_by(UniversityInvite.created_at)
    ):
        invites.setdefault(invite.university_id, []).append(invite)
    attributions = dict(
        (
            await session.execute(
                select(InviteAttribution.invite_id, func.count()).group_by(InviteAttribution.invite_id)
            )
        ).all()
    )
    now = utcnow()
    members = dict(
        (
            await session.execute(
                select(UniversityMembership.university_id, func.count())
                .where(UniversityMembership.revoked_at.is_(None), UniversityMembership.expires_at > now)
                .group_by(UniversityMembership.university_id)
            )
        ).all()
    )
    return [
        UniversityAdminOut(
            id=row.id,
            name=row.name,
            short_name=row.short_name,
            city=row.city,
            country=row.country,
            status=UniversityStatus(row.status),
            domains=sorted(domains.get(row.id, [])),
            invites=[
                InviteAdminOut(
                    id=invite.id,
                    slug=invite.slug,
                    label=invite.label,
                    expires_at=invite.expires_at,
                    revoked_at=invite.revoked_at,
                    attributions=int(attributions.get(invite.id, 0)),
                )
                for invite in invites.get(row.id, [])
            ],
            members=int(members.get(row.id, 0)),
        )
        for row in rows
    ]


async def _university_out(session: AsyncSession, university_id: uuid.UUID) -> UniversityAdminOut:
    return next(row for row in await universities(session) if row.id == university_id)


async def add_university(session: AsyncSession, data: UniversityIn, actor: StaffMember) -> UniversityAdminOut:
    domains = sorted({domain.strip().lower().lstrip("@") for domain in data.domains if domain.strip()})
    bad = [domain for domain in domains if not _domain_ok(domain)]
    if bad or not domains:
        raise invalid({"domains": ["invalid"]}, "Enter e-mail domains such as kestrel.example.")
    taken = list(
        await session.scalars(select(UniversityDomain.domain).where(UniversityDomain.domain.in_(domains)))
    )
    if taken:
        raise conflict("domain_taken", "Another university already uses one of these domains.")
    university = await universities_ops.add_university(
        session,
        name=data.name.strip(),
        short_name=data.short_name.strip(),
        country=data.country,
        domains=domains,
        city=data.city.strip() if data.city else None,
        actor_id=actor.id,
    )
    return await _university_out(session, university.id)


async def _university(session: AsyncSession, university_id: uuid.UUID) -> University:
    university = await session.get(University, university_id)
    if university is None:
        raise not_found("university")
    return university


async def update_university(
    session: AsyncSession, university_id: uuid.UUID, data: UniversityUpdateIn, actor: StaffMember
) -> UniversityAdminOut:
    university = await _university(session, university_id)
    if university.status != data.status:
        _staff_record(
            session,
            "university.status_changed",
            actor,
            subject_type="university",
            subject_id=university.id,
            details={"from": university.status, "to": data.status.value},
        )
        university.status = data.status
        await session.commit()
    return await _university_out(session, university.id)


async def add_invite(
    session: AsyncSession, university_id: uuid.UUID, data: InviteIn, actor: StaffMember
) -> UniversityAdminOut:
    university = await _university(session, university_id)
    await universities_ops.add_invite(
        session,
        university,
        label=data.label.strip() if data.label else None,
        days=data.days,
        actor_id=actor.id,
    )
    return await _university_out(session, university.id)


async def revoke_invite(
    session: AsyncSession, invite_id: uuid.UUID, actor: StaffMember
) -> UniversityAdminOut:
    invite = await session.get(UniversityInvite, invite_id)
    if invite is None:
        raise not_found("invite")
    if invite.revoked_at is None:
        invite.revoked_at = utcnow()
        _staff_record(
            session,
            "university.invite_revoked",
            actor,
            subject_type="university_invite",
            subject_id=invite.id,
        )
        await session.commit()
    return await _university_out(session, invite.university_id)


# --- audit (administrators) ------------------------------------------------------------------------
async def audit_events(
    session: AsyncSession, *, limit: int, before: datetime | None, action: str | None
) -> list[AuditEventOut]:
    query = select(AuditEvent)
    if before is not None:
        query = query.where(AuditEvent.occurred_at < before)
    if action:
        query = query.where(AuditEvent.action.startswith(action, autoescape=True))
    rows = await session.scalars(query.order_by(AuditEvent.occurred_at.desc()).limit(limit))
    return [
        AuditEventOut(
            id=row.id,
            occurred_at=row.occurred_at,
            actor_type=row.actor_type,
            actor_id=row.actor_id,
            action=row.action,
            subject_type=row.subject_type,
            subject_id=row.subject_id,
            details=row.details or {},
        )
        for row in rows
    ]
