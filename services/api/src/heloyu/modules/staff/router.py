"""Staff sign-in and staff accounts: `/admin/v1/auth/*`, `/admin/v1/me`, `/admin/v1/staff` (ADM-01)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import client_ip
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.email import OutgoingEmail, deliver, sender_for
from heloyu.integrations.auth_provider import GoTrueClient, get_auth_provider
from heloyu.modules.auth.schemas import AcceptedOut
from heloyu.modules.staff import service
from heloyu.modules.staff.dependencies import FirstFactorStaff, Staff, StaffPrincipal, require
from heloyu.modules.staff.permissions import Permission
from heloyu.modules.staff.schemas import (
    RefreshIn,
    StaffCreateIn,
    StaffMeOut,
    StaffOut,
    StaffPasswordForgotIn,
    StaffPasswordSetIn,
    StaffSignInIn,
    StaffSignInOut,
    StaffTokensOut,
    StaffUpdateIn,
    TotpEnrolmentOut,
    TotpVerifyIn,
)

router = APIRouter(
    prefix="/admin/v1",
    tags=["admin: staff"],
    responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 429, 503)},
)

Session = Annotated[AsyncSession, Depends(get_session)]
Provider = Annotated[GoTrueClient, Depends(get_auth_provider)]
RedisDep = Annotated[Redis, Depends(get_redis)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
Administrator = Annotated[StaffPrincipal, Depends(require(Permission.STAFF))]


def _mailer(background: BackgroundTasks, settings: Settings) -> service.Mailer:
    sender = sender_for(settings)

    def send(message: OutgoingEmail) -> None:
        background.add_task(deliver, sender, message)

    return send


async def staff_auth(
    request: Request,
    background: BackgroundTasks,
    session: Session,
    redis: RedisDep,
    provider: Provider,
    settings: SettingsDep,
) -> service.StaffAuth:
    return service.StaffAuth(
        session, redis, provider, settings, client_ip(request, settings), _mailer(background, settings)
    )


Auth = Annotated[service.StaffAuth, Depends(staff_auth)]


@router.post("/auth/sign-in")
async def sign_in(data: StaffSignInIn, auth: Auth) -> StaffSignInOut:
    """Password step. The session it returns only works for TOTP set-up or verification."""
    return await auth.sign_in(data)


@router.post("/auth/mfa/enrol")
async def enrol(principal: FirstFactorStaff, auth: Auth) -> TotpEnrolmentOut:
    return await auth.enrol(principal)


@router.post("/auth/mfa/verify")
async def verify(data: TotpVerifyIn, principal: FirstFactorStaff, auth: Auth) -> StaffTokensOut:
    """TOTP step: returns an aal2 session, the only kind the admin routes accept."""
    return await auth.verify(principal, data)


@router.post("/auth/refresh")
async def refresh(data: RefreshIn, auth: Auth) -> StaffTokensOut:
    return await auth.refresh(data.refresh_token)


@router.post("/auth/sign-out", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out(principal: FirstFactorStaff, auth: Auth) -> None:
    await auth.sign_out(principal)


@router.post("/auth/password/forgot", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(data: StaffPasswordForgotIn, auth: Auth) -> AcceptedOut:
    """Always 202; an active staff address gets a code by e-mail."""
    await auth.forgot_password(data)
    return AcceptedOut()


@router.post("/auth/password/set", status_code=status.HTTP_204_NO_CONTENT)
async def set_password(data: StaffPasswordSetIn, auth: Auth) -> None:
    """Choose a password with an e-mailed code (new staff, or a forgotten password). Ends every session."""
    await auth.set_password(data)


@router.get("/me")
async def me(principal: Staff) -> StaffMeOut:
    return service.me_out(principal.member)


@router.get("/staff")
async def list_staff(_: Administrator, session: Session) -> list[StaffOut]:
    return await service.list_staff(session)


@router.post("/staff", status_code=status.HTTP_201_CREATED)
async def create_staff(
    data: StaffCreateIn,
    principal: Administrator,
    session: Session,
    provider: Provider,
    background: BackgroundTasks,
    settings: SettingsDep,
) -> StaffOut:
    """A new member gets a code by e-mail to choose their password; TOTP is set up at first sign-in."""
    return await service.create_staff(
        session, provider, _mailer(background, settings), data, actor=principal.member
    )


@router.patch("/staff/{member_id}")
async def update_staff(
    member_id: uuid.UUID,
    data: StaffUpdateIn,
    principal: Administrator,
    session: Session,
    provider: Provider,
    redis: RedisDep,
    settings: SettingsDep,
) -> StaffOut:
    return await service.update_staff(
        session, provider, redis, settings, member_id, data, actor=principal.member
    )


@router.post("/staff/{member_id}/reset-mfa", status_code=status.HTTP_204_NO_CONTENT)
async def reset_mfa(
    member_id: uuid.UUID,
    principal: Administrator,
    session: Session,
    provider: Provider,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await service.reset_mfa(session, provider, redis, settings, member_id, actor=principal.member)
