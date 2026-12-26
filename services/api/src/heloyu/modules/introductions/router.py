"""Partner introductions for the app (MAT-01, 02, 07 to 10). Every route is for an active account, about
itself: there is no way to look anyone up, and an introduction or photo you're not in is a 404."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import ActiveAccount
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import AppError, ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.infrastructure.storage import Storage, get_storage
from heloyu.modules.introductions import hello, jobs
from heloyu.modules.introductions import service as introductions
from heloyu.modules.introductions.schemas import (
    Action,
    EndPartnershipIn,
    FormatName,
    HelloIn,
    HelloOut,
    IntroductionOut,
    MatchingOut,
)
from heloyu.modules.switches.service import is_paused

router = APIRouter(
    tags=["introductions"],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429)},
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
AppSettings = Annotated[Settings, Depends(get_settings)]
StorageDep = Annotated[Storage, Depends(get_storage)]
MATCHING_WRITES = Limit("matching_write", 60, 3600)


async def _limit_writes(principal: ActiveAccount, redis: RedisClient) -> None:
    await enforce(redis, MATCHING_WRITES, str(principal.user.id))


async def _available(session: Session, settings: AppSettings) -> None:
    """Matching is a server setting (off in production until launch) and a staff pause switch."""
    if not settings.matching_on or await is_paused(session, "matching"):
        raise AppError(status.HTTP_409_CONFLICT, "matching_unavailable", "Introductions are paused for now.")


Writes = Depends(_limit_writes)
Available = Depends(_available)


@router.get("/v1/me/matching")
async def read_matching(
    principal: ActiveAccount, session: Session, redis: RedisClient, settings: AppSettings
) -> MatchingOut:
    """Where you are, per format: idle, waiting, paused or matched; an open introduction; and, only when
    it's true, that nobody fits yet, with choices that could change it."""
    out = await introductions.matching_out(session, redis, settings, principal.user.id)
    await session.commit()  # an introduction that just expired is saved as expired
    return out


@router.post("/v1/me/matching/circle/allow-backup", dependencies=[Writes])
async def allow_backup(
    principal: ActiveAccount, session: Session, redis: RedisClient, settings: AppSettings
) -> MatchingOut:
    from heloyu.modules.profiles.models import Preferences

    pref = await session.get(Preferences, principal.user.id, with_for_update=True)
    if pref:
        pref.exchange_only = False
    await session.commit()
    return await introductions.matching_out(session, redis, settings, principal.user.id)


@router.post("/v1/me/matching/{format}/{action}", dependencies=[Writes])
async def change_matching(
    format: FormatName,
    action: Action,
    principal: ActiveAccount,
    session: Session,
    redis: RedisClient,
    settings: AppSettings,
) -> MatchingOut:
    """Ask to be introduced, pause, resume or stop. Doing the same thing twice changes nothing more."""
    user_id = principal.user.id
    if action in ("start", "resume"):
        await _available(session, settings)
        from heloyu.modules.questions.service import ready_many

        if user_id not in await ready_many(session, [user_id]):
            raise AppError(
                409, "profile_incomplete", "Review the introduction notice and finish the questions."
            )
        await introductions.start(session, redis, user_id, format, settings)
    elif action == "pause":
        await introductions.pause(session, redis, user_id, format)
    else:
        await introductions.cancel(session, redis, user_id, format)
    await session.commit()
    if action in ("start", "resume"):
        jobs.enqueue_pass()  # someone may fit right now: no need to wait for the next minute
    return await introductions.matching_out(session, redis, settings, user_id)


@router.get("/v1/introductions/{introduction_id}")
async def read_introduction(
    introduction_id: uuid.UUID, principal: ActiveAccount, session: Session, settings: AppSettings
) -> IntroductionOut:
    out = await introductions.introduction_out(session, settings, principal.user.id, introduction_id)
    await session.commit()
    return out


async def _respond(
    introduction_id: uuid.UUID,
    accept: bool,
    principal: ActiveAccount,
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    keep_waiting: bool = False,
) -> IntroductionOut:
    try:
        await introductions.respond(
            session, redis, settings, principal.user.id, introduction_id, accept, keep_waiting=keep_waiting
        )
    except AppError as error:
        if error.code == "introduction_expired":
            await session.commit()  # the expiry stands even though the answer came too late
        raise
    await session.commit()
    return await introductions.introduction_out(session, settings, principal.user.id, introduction_id)


@router.post("/v1/introductions/{introduction_id}/keep-waiting", dependencies=[Writes])
async def keep_waiting(
    introduction_id: uuid.UUID,
    principal: ActiveAccount,
    session: Session,
    redis: RedisClient,
    settings: AppSettings,
) -> IntroductionOut:
    return await _respond(introduction_id, False, principal, session, redis, settings, True)


@router.post("/v1/introductions/{introduction_id}/accept", dependencies=[Writes])
async def accept_introduction(
    introduction_id: uuid.UUID,
    principal: ActiveAccount,
    session: Session,
    redis: RedisClient,
    settings: AppSettings,
) -> IntroductionOut:
    """Say hello. The room opens only when everyone has said yes; nobody learns who said it first."""
    return await _respond(introduction_id, True, principal, session, redis, settings)


@router.post("/v1/introductions/{introduction_id}/decline", dependencies=[Writes])
async def decline_introduction(
    introduction_id: uuid.UUID,
    principal: ActiveAccount,
    session: Session,
    redis: RedisClient,
    settings: AppSettings,
) -> IntroductionOut:
    """Not now. The other person is told only that this introduction ended, never who or why."""
    return await _respond(introduction_id, False, principal, session, redis, settings)


@router.post("/v1/introductions/{introduction_id}/withdraw", dependencies=[Writes])
async def withdraw_yes(
    introduction_id: uuid.UUID, principal: ActiveAccount, session: Session, settings: AppSettings
) -> IntroductionOut:
    """Take back your hello while the other person hasn't answered. They never learn either way."""
    try:
        await introductions.withdraw_yes(session, settings, principal.user.id, introduction_id)
    except AppError as error:
        if error.code == "introduction_expired":
            await session.commit()
        raise
    await session.commit()
    return await introductions.introduction_out(session, settings, principal.user.id, introduction_id)


@router.get(
    "/v1/introductions/{introduction_id}/people/{user_id}/photo",
    response_class=Response,
    responses={200: {"content": {"image/webp": {}}, "description": "The photo (WebP)."}},
)
async def introduction_photo(
    introduction_id: uuid.UUID,
    user_id: uuid.UUID,
    principal: ActiveAccount,
    session: Session,
    storage: StorageDep,
) -> Response:
    """Another participant's photo, only while their photo tier allows it. Never cached anywhere."""
    photo = await introductions.photo_of(session, principal.user.id, introduction_id, user_id)
    data = await storage.get(photo.storage_key)
    if data is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "not_found", "There is no photo.")
    return Response(
        content=data,
        media_type=photo.content_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/v1/me/partnership/end", dependencies=[Writes], status_code=status.HTTP_204_NO_CONTENT)
async def end_partnership(
    principal: ActiveAccount, session: Session, redis: RedisClient, data: EndPartnershipIn | None = None
) -> Response:
    """End a partnership. You won't be introduced to each other again; either of you may ask for someone
    new. Name the room with `room_id`; without it, the only partnership ends, and with several the request
    is refused (409 `several_partnerships`). Ending nothing is not an error."""
    room_id = data.room_id if data is not None else None
    await introductions.end_partnership(session, redis, principal.user.id, room_id=room_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/v1/me/hello")
async def read_hello(principal: ActiveAccount, session: Session) -> HelloOut:
    return HelloOut(text=await hello.read(session, principal.user.id))


@router.put("/v1/me/hello", dependencies=[Writes])
async def save_hello(data: HelloIn, principal: ActiveAccount, session: Session) -> HelloOut:
    """Your hello: optional, up to 140 characters, no links or contact details. Only people you're
    introduced to, or share a room with, see it."""
    text = await hello.save(session, principal.user.id, data.text)
    await session.commit()
    return HelloOut(text=text)
