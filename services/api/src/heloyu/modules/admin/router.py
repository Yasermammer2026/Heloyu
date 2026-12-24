"""Staff operations under `/admin/v1` (ADM-01 to ADM-03).

Each route names its permission from the approved RBAC matrix."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session, get_sessionmaker
from heloyu.infrastructure.email import OutgoingEmail, deliver, sender_for
from heloyu.integrations.auth_provider import GoTrueClient, get_auth_provider
from heloyu.modules.admin import matching, service
from heloyu.modules.admin.schemas import (
    AdminAccountOut,
    AppealAdminOut,
    AppealDecisionIn,
    AuditEventOut,
    CaseDetailOut,
    CaseMoveIn,
    CaseSummaryOut,
    InviteIn,
    LanguageAdminOut,
    LanguageUpdateIn,
    MatchingOverviewOut,
    RestrictIn,
    StatsOut,
    SupportAdminOut,
    SupportUpdateIn,
    SwitchIn,
    SwitchName,
    SwitchOut,
    UniversityAdminOut,
    UniversityIn,
    UniversityUpdateIn,
)
from heloyu.modules.audit.service import record
from heloyu.modules.safety.models import AppealStatus, CaseStatus, SupportStatus
from heloyu.modules.staff.dependencies import StaffPrincipal, require
from heloyu.modules.staff.permissions import Permission

router = APIRouter(
    prefix="/admin/v1",
    tags=["admin"],
    responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 503)},
)

Session = Annotated[AsyncSession, Depends(get_session)]
Provider = Annotated[GoTrueClient, Depends(get_auth_provider)]
Overview = Annotated[StaffPrincipal, Depends(require(Permission.OVERVIEW))]
Accounts = Annotated[StaffPrincipal, Depends(require(Permission.ACCOUNTS))]
Safety = Annotated[StaffPrincipal, Depends(require(Permission.SAFETY))]
Support = Annotated[StaffPrincipal, Depends(require(Permission.SUPPORT))]
Catalogue = Annotated[StaffPrincipal, Depends(require(Permission.CATALOGUE))]
Audit = Annotated[StaffPrincipal, Depends(require(Permission.AUDIT))]
Switches = Annotated[StaffPrincipal, Depends(require(Permission.SWITCHES))]
RedisClient = Annotated[Redis, Depends(get_redis)]


@router.get("/stats")
async def stats(_: Overview, session: Session) -> StatsOut:
    """Aggregate counts only; no person is identifiable from them."""
    return await service.stats(session)


@router.get("/matching")
async def matching_overview(
    _: Overview, session: Session, redis: RedisClient, settings: Annotated[Settings, Depends(get_settings)]
) -> MatchingOverviewOut:
    """How matching is going, in aggregates only: small groups hidden, fictional people left out."""
    return await matching.overview(session, redis, settings)


@router.put("/switches/{name}")
async def set_switch(
    name: SwitchName, data: SwitchIn, principal: Switches, session: Session
) -> list[SwitchOut]:
    """Pause or resume matching or AI help for everyone, at once (audited)."""
    return await matching.set_switch(session, name, data, principal.member)


@router.get("/accounts/lookup")
async def find_account(
    _: Accounts,
    session: Session,
    provider: Provider,
    email: Annotated[str | None, Query(max_length=254)] = None,
    account_id: Annotated[uuid.UUID | None, Query(alias="id")] = None,
) -> AdminAccountOut:
    """Exact lookup by id or whole e-mail address; there is no list of people."""
    return await service.find_account(session, provider, email=email, account_id=account_id)


@router.get("/cases")
async def cases(
    _: Safety, session: Session, case_status: Annotated[CaseStatus | None, Query(alias="status")] = None
) -> list[CaseSummaryOut]:
    return await service.cases(session, case_status)


@router.get("/cases/{case_id}")
async def case_detail(case_id: uuid.UUID, principal: Safety, session: Session) -> CaseDetailOut:
    detail = await service.case_detail(session, case_id)
    if any(item.page or item.hello for item in detail.reports_list):
        record(
            session,
            "case.evidence_viewed",
            actor_type="staff",
            actor_id=principal.member.id,
            subject_type="case",
            subject_id=case_id,
        )
        await session.commit()
    return detail


@router.post("/cases/{case_id}/move")
async def move_case(
    case_id: uuid.UUID, data: CaseMoveIn, principal: Safety, session: Session
) -> CaseDetailOut:
    return await service.move_case(session, case_id, data, principal.member)


@router.post("/accounts/{user_id}/restriction", status_code=status.HTTP_201_CREATED)
async def restrict(
    user_id: uuid.UUID, data: RestrictIn, principal: Safety, session: Session, provider: Provider
) -> AdminAccountOut:
    """Takes effect on the person's next request; they can still see why, appeal and contact support."""
    return await service.restrict(session, provider, user_id, data, principal.member)


@router.post("/restrictions/{restriction_id}/lift")
async def lift(
    restriction_id: uuid.UUID, principal: Safety, session: Session, provider: Provider
) -> AdminAccountOut:
    return await service.lift(session, provider, restriction_id, principal.member)


@router.get("/appeals")
async def appeals(
    principal: Safety,
    session: Session,
    appeal_status: Annotated[AppealStatus | None, Query(alias="status")] = None,
) -> list[AppealAdminOut]:
    return await service.appeals(session, principal.member, appeal_status)


@router.post("/appeals/{appeal_id}/decision", status_code=status.HTTP_204_NO_CONTENT)
async def decide_appeal(
    appeal_id: uuid.UUID, data: AppealDecisionIn, principal: Safety, session: Session
) -> None:
    """Decided by someone other than the person who restricted the account."""
    await service.decide_appeal(session, appeal_id, data, principal.member)


@router.get("/support")
async def support_requests(
    _: Support,
    session: Session,
    support_status: Annotated[SupportStatus | None, Query(alias="status")] = None,
) -> list[SupportAdminOut]:
    return await service.support_requests(session, support_status)


@router.patch("/support/{request_id}")
async def update_support(
    request_id: uuid.UUID, data: SupportUpdateIn, principal: Support, session: Session
) -> SupportAdminOut:
    return await service.update_support(session, request_id, data, principal.member)


@router.get("/languages")
async def languages(_: Catalogue, session: Session) -> list[LanguageAdminOut]:
    return await service.languages(session)


@router.patch("/languages/{code}")
async def update_language(
    code: str,
    data: LanguageUpdateIn,
    principal: Catalogue,
    session: Session,
    provider: Provider,
    background: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_settings)],
) -> LanguageAdminOut:
    """Opening a language tells its waiting list (people who kept their contact consent), once each."""
    out, opened = await service.update_language(session, code, data, principal.member)
    if opened is not None:
        sender = sender_for(settings)

        def send(message: OutgoingEmail) -> None:
            background.add_task(deliver, sender, message)

        background.add_task(service.notify_waitlist, get_sessionmaker(), provider, send, opened)
    return out


@router.get("/universities")
async def universities(_: Catalogue, session: Session) -> list[UniversityAdminOut]:
    return await service.universities(session)


@router.post("/universities", status_code=status.HTTP_201_CREATED)
async def add_university(data: UniversityIn, principal: Catalogue, session: Session) -> UniversityAdminOut:
    return await service.add_university(session, data, principal.member)


@router.patch("/universities/{university_id}")
async def update_university(
    university_id: uuid.UUID, data: UniversityUpdateIn, principal: Catalogue, session: Session
) -> UniversityAdminOut:
    return await service.update_university(session, university_id, data, principal.member)


@router.post("/universities/{university_id}/invites", status_code=status.HTTP_201_CREATED)
async def add_invite(
    university_id: uuid.UUID, data: InviteIn, principal: Catalogue, session: Session
) -> UniversityAdminOut:
    return await service.add_invite(session, university_id, data, principal.member)


@router.post("/invites/{invite_id}/revoke")
async def revoke_invite(invite_id: uuid.UUID, principal: Catalogue, session: Session) -> UniversityAdminOut:
    return await service.revoke_invite(session, invite_id, principal.member)


@router.get("/audit")
async def audit(
    _: Audit,
    session: Session,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    before: datetime | None = None,
    action: Annotated[str | None, Query(max_length=64)] = None,
) -> list[AuditEventOut]:
    return await service.audit_events(session, limit=limit, before=before, action=action)
