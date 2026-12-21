from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Query, Request, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import EligibleAccount, client_ip
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import AppError, ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.email import OutgoingEmail, deliver, sender_for
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.modules.universities import service as campus
from heloyu.modules.universities.schemas import (
    AttributionOut,
    CampusCodeIn,
    CampusCodeOut,
    CampusOut,
    CampusVerifyIn,
    InviteIn,
    InviteOut,
    UniversityOut,
)

router = APIRouter(
    tags=["campus"],
    responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 410, 422, 429)},
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Slug = Annotated[str, Path(min_length=6, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")]

# Lookups are public (which universities offer Campus is not secret) but limited, so invite slugs and
# the domain list can't be harvested quickly.
CAMPUS_LOOKUPS = Limit("campus_lookup", 30, 60)
CAMPUS_CODES = Limit("campus_code", 5, 3600)  # per account and per university address
CAMPUS_VERIFIES = Limit("campus_verify", 20, 3600)  # per account (each code also allows 5 tries)
INVITE_WRITES = Limit("invite_write", 20, 3600)


@router.get("/v1/universities/match")
async def match_university(
    request: Request,
    session: Session,
    redis: RedisClient,
    settings: AppSettings,
    email: Annotated[str, Query(min_length=3, max_length=254, description="A university e-mail address.")],
) -> UniversityOut:
    """Which university issues this address (V3 p. 8 shows it under the field as the person types)."""
    await enforce(redis, CAMPUS_LOOKUPS, client_ip(request, settings))
    _, domain = campus.normalise_email(email)
    university = await campus.university_for_domain(session, domain)
    if university is None:
        raise AppError(404, "unknown_university", "Heloyu doesn't know this university yet.")
    return campus.university_out(university)


@router.get("/v1/invites/{slug}")
async def get_invite(
    slug: Slug, request: Request, session: Session, redis: RedisClient, settings: AppSettings
) -> InviteOut:
    """What an invite link shows before sign-in: the university and whether the link still works."""
    await enforce(redis, CAMPUS_LOOKUPS, client_ip(request, settings))
    return await campus.invite(session, slug)


@router.put("/v1/me/invite")
async def attribute_invite(
    body: InviteIn, principal: EligibleAccount, session: Session, redis: RedisClient
) -> AttributionOut:
    """Record the invite that brought the person (first one wins)."""
    await enforce(redis, INVITE_WRITES, str(principal.user.id))
    return await campus.attribute(session, principal.user, body.slug)


@router.get("/v1/me/campus")
async def my_campus(principal: EligibleAccount, session: Session) -> CampusOut:
    return await campus.campus(session, principal.user)


def _verification(
    session: Session, redis: RedisClient, settings: AppSettings, background: BackgroundTasks
) -> campus.CampusVerification:
    sender = sender_for(settings)

    def send_email(message: OutgoingEmail) -> None:
        background.add_task(deliver, sender, message)

    return campus.CampusVerification(session, redis, settings, send_email)


Verification = Annotated[campus.CampusVerification, Depends(_verification)]


@router.post("/v1/me/campus/code", status_code=status.HTTP_202_ACCEPTED)
async def send_campus_code(
    body: CampusCodeIn, principal: EligibleAccount, verification: Verification, redis: RedisClient
) -> CampusCodeOut:
    """E-mail a six-digit code to a university address (the address itself is not kept)."""
    address, _ = campus.normalise_email(body.email)
    await enforce(redis, CAMPUS_CODES, str(principal.user.id), f"address:{address}")
    university, ttl = await verification.send_code(principal.user, address)
    return CampusCodeOut(university=campus.university_out(university), expires_in=ttl)


@router.post("/v1/me/campus/verify")
async def verify_campus_code(
    body: CampusVerifyIn,
    request: Request,
    principal: EligibleAccount,
    verification: Verification,
    redis: RedisClient,
    settings: AppSettings,
) -> CampusOut:
    await enforce(redis, CAMPUS_VERIFIES, str(principal.user.id))
    return await verification.verify(principal.user, body.code, client_ip(request, settings))


@router.delete("/v1/me/campus", status_code=status.HTTP_204_NO_CONTENT)
async def leave_campus(
    request: Request, principal: EligibleAccount, session: Session, settings: AppSettings
) -> Response:
    """End the membership (also when there is none). Campus scope stops working at once."""
    await campus.leave(session, principal.user, client_ip(request, settings))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
