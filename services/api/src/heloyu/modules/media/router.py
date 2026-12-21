from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import EligibleAccount
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import AppError, ErrorResponse, invalid
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.infrastructure.storage import Storage, get_storage
from heloyu.modules.media import service as media
from heloyu.modules.media.images import CONTENT_TYPE
from heloyu.modules.media.schemas import PhotoOut

router = APIRouter(
    tags=["profile"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 413, 422, 429)}
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
StorageDep = Annotated[Storage, Depends(get_storage)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
PHOTO_UPLOADS = Limit("photo_upload", 20, 3600)
MULTIPART_OVERHEAD = 64 * 1024


@router.put("/v1/me/photo")
async def put_photo(
    request: Request,
    photo: Annotated[UploadFile, File(description="JPEG, PNG or WebP, at most 5 MB.")],
    principal: EligibleAccount,
    session: Session,
    redis: RedisClient,
    storage: StorageDep,
    settings: SettingsDep,
) -> PhotoOut:
    """Sets or replaces the optional profile photo. It is cleaned (upright, at most 1080 px, no
    metadata) and kept private: only its owner can fetch it in Phase 3."""
    declared = request.headers.get("content-length")
    if (
        declared is not None
        and declared.isdigit()
        and int(declared) > settings.photo_max_bytes + MULTIPART_OVERHEAD
    ):
        raise AppError(status.HTTP_413_CONTENT_TOO_LARGE, "too_large", "Choose a photo under 5 MB.")
    await enforce(redis, PHOTO_UPLOADS, str(principal.user.id))
    data = await photo.read(settings.photo_max_bytes + 1)
    row, old_key = await media.replace_photo(session, storage, principal.user, data, settings.photo_max_bytes)
    await media.commit_or_discard(session, storage, row.storage_key)
    await media.discard(storage, old_key)
    result = media.photo_out(row)
    if result is None:  # pragma: no cover - a row was just stored
        raise invalid({"photo": ["unreadable"]})
    return result


@router.get(
    "/v1/me/photo",
    response_class=Response,
    responses={200: {"content": {CONTENT_TYPE: {}}, "description": "The photo (WebP)."}},
)
async def get_photo(principal: EligibleAccount, session: Session, storage: StorageDep) -> Response:
    """The owner's photo bytes. Not cached by shared caches; never public."""
    photo = await media.current_photo(session, principal.user.id)
    data = await storage.get(photo.storage_key) if photo else None
    if photo is None or data is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "not_found", "There is no photo.")
    return Response(
        content=data,
        media_type=photo.content_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/v1/me/photo", status_code=status.HTTP_204_NO_CONTENT)
async def delete_photo(principal: EligibleAccount, session: Session, storage: StorageDep) -> None:
    """Removes the photo. Removing when there is none is not an error."""
    key = await media.remove_photo(session, principal.user)
    await session.commit()
    await media.discard(storage, key)
