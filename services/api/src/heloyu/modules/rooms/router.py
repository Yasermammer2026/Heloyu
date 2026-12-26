"""Rooms for the app (4.6). Members only: everything here is 404 for anyone else, former members included."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import ActiveAccount
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import AppError, ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.infrastructure.storage import Storage, get_storage
from heloyu.modules.rooms import breaks
from heloyu.modules.rooms import service as rooms
from heloyu.modules.rooms.schemas import BreakIn, CloseIn, MuteIn, RoomListItemOut, RoomOut

router = APIRouter(
    tags=["rooms"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429)}
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
StorageDep = Annotated[Storage, Depends(get_storage)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Locale = Annotated[str, Query(min_length=2, max_length=35, pattern=r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$")]
ROOM_WRITES = Limit("room_write", 120, 3600)


async def _limit_writes(principal: ActiveAccount, redis: RedisClient) -> None:
    await enforce(redis, ROOM_WRITES, str(principal.user.id))


Writes = Depends(_limit_writes)


@router.get("/v1/rooms")
async def list_rooms(principal: ActiveAccount, session: Session) -> list[RoomListItemOut]:
    """Your current rooms (Talk): your partner first, then your circle."""
    return await rooms.rooms_of(session, principal.user.id)


@router.get("/v1/rooms/{room_id}")
async def read_room(
    room_id: uuid.UUID, principal: ActiveAccount, session: Session, locale: Locale = "en"
) -> RoomOut:
    """The room: its people as each allows, their hellos, the opening question, language and levels."""
    return await rooms.room_out(session, principal.user.id, room_id, locale)


@router.put("/v1/rooms/{room_id}/mute", dependencies=[Writes], status_code=status.HTTP_204_NO_CONTENT)
async def mute_room(room_id: uuid.UUID, data: MuteIn, principal: ActiveAccount, session: Session) -> Response:
    """Mute or unmute. Private: nobody else learns it."""
    await rooms.set_muted(session, principal.user.id, room_id, data.muted)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/v1/rooms/{room_id}/break", dependencies=[Writes], status_code=status.HTTP_204_NO_CONTENT)
async def set_break(
    room_id: uuid.UUID,
    data: BreakIn,
    principal: ActiveAccount,
    session: Session,
    redis: RedisClient,
    settings: AppSettings,
) -> Response:
    """Start a break, signal readiness or withdraw it from this partnership (CIR-10).
    A circle has no breaks (409 `not_a_partnership`)."""
    await breaks.set_break(
        session, redis, settings, principal.user.id, room_id, data.on_break, withdraw=data.withdraw
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/v1/rooms/{room_id}/leave", dependencies=[Writes], status_code=status.HTTP_204_NO_CONTENT)
async def leave_room(
    room_id: uuid.UUID, principal: ActiveAccount, session: Session, redis: RedisClient
) -> Response:
    """Leave now. Leaving a partner room ends the partnership; a circle carries on without you."""
    await rooms.leave(session, redis, principal.user.id, room_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/v1/rooms/{room_id}/people/{user_id}/close",
    dependencies=[Writes],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def set_close(
    room_id: uuid.UUID, user_id: uuid.UUID, data: CloseIn, principal: ActiveAccount, session: Session
) -> Response:
    """Let this one person see your Close lines, or stop. Takes effect on their next read."""
    await rooms.set_close(session, principal.user.id, room_id, user_id, data.close)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/v1/rooms/{room_id}/people/{user_id}/photo",
    response_class=Response,
    responses={200: {"content": {"image/webp": {}}, "description": "The photo (WebP)."}},
)
async def room_photo(
    room_id: uuid.UUID, user_id: uuid.UUID, principal: ActiveAccount, session: Session, storage: StorageDep
) -> Response:
    """A member's photo, only while their photo tier allows it. Never cached anywhere."""
    photo = await rooms.photo_of(session, principal.user.id, room_id, user_id)
    data = await storage.get(photo.storage_key)
    if data is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "not_found", "There is no photo.")
    return Response(
        content=data,
        media_type=photo.content_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
