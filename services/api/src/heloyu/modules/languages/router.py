from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import EligibleAccount, client_ip
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import AppError, ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.modules.languages import service as catalogue
from heloyu.modules.languages.schemas import (
    Format,
    LanguageDetail,
    LanguagePage,
    Locale,
    WaitlistIn,
    WaitlistOut,
)

router = APIRouter(
    tags=["languages"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429)}
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
Code = Annotated[str, Path(min_length=2, max_length=35)]
LocaleQuery = Annotated[Locale, Query(description="Language for the names shown.")]

CATALOGUE_READS = Limit("languages_read", 120, 60)
WAITLIST_WRITES = Limit("waitlist_write", 30, 3600)


async def _limit_reads(request: Request, redis: RedisClient, settings: Settings) -> None:
    await enforce(redis, CATALOGUE_READS, client_ip(request, settings))


@router.get("/v1/languages")
async def search_languages(
    request: Request,
    session: Session,
    redis: RedisClient,
    settings: Annotated[Settings, Depends(get_settings)],
    q: Annotated[str, Query(max_length=100, description="Any name in any script; empty lists all.")] = "",
    locale: LocaleQuery = "en",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LanguagePage:
    """Search the public catalogue: languages and dialects, including ones not yet open for matching."""
    await _limit_reads(request, redis, settings)
    items, next_offset = await catalogue.search(session, q, locale, limit, offset)
    return LanguagePage(items=items, next_offset=next_offset)


@router.get("/v1/languages/{code}")
async def get_language(
    code: Code,
    request: Request,
    session: Session,
    redis: RedisClient,
    settings: Annotated[Settings, Depends(get_settings)],
    locale: LocaleQuery = "en",
) -> LanguageDetail:
    """One language with its dialects."""
    await _limit_reads(request, redis, settings)
    return await catalogue.detail(session, code, locale)


@router.get("/v1/me/waitlists")
async def my_waitlists(principal: EligibleAccount, session: Session) -> list[WaitlistOut]:
    return await catalogue.waitlists(session, principal.user, principal.user.language)


@router.put("/v1/me/waitlists/{code}/{format}")
async def join_waitlist(
    code: Code,
    format: Format,
    data: WaitlistIn,
    response: Response,
    principal: EligibleAccount,
    session: Session,
    redis: RedisClient,
) -> WaitlistOut:
    """Join (201) or update (200) a waiting list. Joining records permission to be told when it opens."""
    await enforce(redis, WAITLIST_WRITES, str(principal.user.id))
    for attempt in range(2):
        try:
            entry, created = await catalogue.join_waitlist(session, principal.user, code, format, data)
            await session.commit()
            break
        except IntegrityError:
            # The same person joined the same list at the same moment: the other request won; update it.
            await session.rollback()
            await session.refresh(principal.user)
            if attempt:
                raise AppError(409, "conflict", "Try again.") from None
    response.status_code = 201 if created else 200
    return await catalogue.waitlist_out(session, entry, principal.user.language)


@router.delete("/v1/me/waitlists/{code}/{format}", status_code=204)
async def leave_waitlist(
    code: Code,
    format: Format,
    principal: EligibleAccount,
    session: Session,
    redis: RedisClient,
) -> None:
    """Leave a waiting list and withdraw the permission to be contacted about it."""
    await enforce(redis, WAITLIST_WRITES, str(principal.user.id))
    await catalogue.leave_waitlist(session, principal.user, code, format)
    await session.commit()
