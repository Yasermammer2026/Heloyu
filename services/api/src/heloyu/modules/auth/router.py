from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Query, Request, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import RestrictableAccount, client_ip
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.email import OutgoingEmail, deliver, sender_for
from heloyu.integrations.auth_provider import GoTrueClient, get_auth_provider
from heloyu.modules.auth.schemas import (
    PASSWORD_MIN_LENGTH,
    AcceptedOut,
    AuthOptionsOut,
    ForgotPasswordIn,
    OAuthExchangeIn,
    OAuthStartOut,
    RefreshIn,
    RegisterIn,
    ResetPasswordIn,
    SessionOut,
    SignInIn,
    SignOutIn,
    VerifyIn,
)
from heloyu.modules.auth.service import AuthService, enabled_providers

router = APIRouter(
    prefix="/v1/auth",
    tags=["auth"],
    responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 409, 422, 429, 503)},
)


async def auth_service(
    request: Request,
    background: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_session)],
    redis: Annotated[Redis, Depends(get_redis)],
    provider: Annotated[GoTrueClient, Depends(get_auth_provider)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthService:
    sender = sender_for(settings)

    def send_email(message: OutgoingEmail) -> None:
        background.add_task(deliver, sender, message)

    return AuthService(session, redis, provider, settings, client_ip(request, settings), send_email)


Service = Annotated[AuthService, Depends(auth_service)]


@router.post("/register", status_code=status.HTTP_202_ACCEPTED)
async def register(data: RegisterIn, service: Service) -> AcceptedOut:
    """Start registration. Always 202 for a well-formed request; the e-mail carries a 6-digit code."""
    await service.register(data)
    return AcceptedOut()


@router.post("/verify")
async def verify(data: VerifyIn, service: Service) -> SessionOut:
    """Confirm the e-mail with the code, from the registering device. Creates the Heloyu account."""
    return await service.verify(data)


@router.post("/sign-in")
async def sign_in(data: SignInIn, service: Service) -> SessionOut:
    return await service.sign_in(data)


@router.post("/refresh")
async def refresh(data: RefreshIn, service: Service) -> SessionOut:
    """Rotate the refresh token. Reusing an old one ends the whole session family."""
    return await service.refresh(data.refresh_token)


@router.post("/sign-out", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out(data: SignOutIn, principal: RestrictableAccount, service: Service) -> Response:
    await service.sign_out(
        principal.user, principal.access_token, principal.claims.session_id, data.everywhere
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(data: ForgotPasswordIn, service: Service) -> AcceptedOut:
    """Always 202. A registered, confirmed address receives a reset code."""
    await service.forgot_password(data)
    return AcceptedOut()


@router.post("/password/reset")
async def reset_password(data: ResetPasswordIn, service: Service) -> SessionOut:
    """Set a new password with the code; every other session ends."""
    return await service.reset_password(data)


@router.get("/options")
async def auth_options(settings: Annotated[Settings, Depends(get_settings)]) -> AuthOptionsOut:
    """Public: which sign-in options the app may show (no secrets), and the sign-up rules."""
    return AuthOptionsOut(
        providers=enabled_providers(settings),
        minimum_age=settings.minimum_age,
        password_min_length=PASSWORD_MIN_LENGTH,
    )


@router.get("/oauth/{provider}/authorize")
async def oauth_authorize(
    service: Service,
    provider: Annotated[str, Path(pattern=r"^[a-z]{2,20}$")],
    code_challenge: Annotated[str, Query(pattern=r"^[A-Za-z0-9_-]{43}$")],
) -> OAuthStartOut:
    """The URL the app opens in a browser for PKCE sign-in; it returns to heloyu://auth/callback?code=…"""
    return OAuthStartOut(authorize_url=service.oauth_authorize_url(provider, code_challenge))


@router.post("/oauth/exchange")
async def oauth_exchange(data: OAuthExchangeIn, service: Service) -> SessionOut:
    """Exchange the callback code (with the PKCE verifier). New accounts must confirm eligibility next."""
    return await service.oauth_exchange(data)
