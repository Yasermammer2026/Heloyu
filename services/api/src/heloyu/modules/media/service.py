"""Profile photos: one per person, private, replaced or removed at any time."""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.infrastructure.models import utcnow
from heloyu.infrastructure.storage import Storage
from heloyu.modules.accounts.models import User
from heloyu.modules.media.images import CONTENT_TYPE, prepare_photo
from heloyu.modules.media.models import MediaObject
from heloyu.modules.media.schemas import PhotoOut

log = logging.getLogger(__name__)
PROFILE_PHOTO = "profile_photo"


async def current_photo(session: AsyncSession, owner_id: uuid.UUID) -> MediaObject | None:
    return await session.scalar(
        select(MediaObject).where(
            MediaObject.owner_id == owner_id,
            MediaObject.kind == PROFILE_PHOTO,
            MediaObject.deleted_at.is_(None),
        )
    )


def photo_out(photo: MediaObject | None) -> PhotoOut | None:
    if photo is None:
        return None
    return PhotoOut(width=photo.width, height=photo.height, updated_at=photo.created_at)


async def replace_photo(
    session: AsyncSession, storage: Storage, user: User, data: bytes, max_bytes: int
) -> tuple[MediaObject, str | None]:
    """Stores the cleaned photo and retires the old one. Returns the new row and the old object's key,
    which the caller deletes from storage once the change is committed."""
    photo = prepare_photo(data, max_bytes)
    key = f"photos/{user.id}/{uuid.uuid4()}.webp"
    await storage.put(key, photo.data, CONTENT_TYPE)
    try:
        old = await current_photo(session, user.id)
        old_key = None
        if old is not None:
            old.deleted_at = utcnow()
            old_key = old.storage_key
            await session.flush()  # the partial unique index allows one current photo
        row = MediaObject(
            owner_id=user.id,
            kind=PROFILE_PHOTO,
            storage_key=key,
            content_type=CONTENT_TYPE,
            size_bytes=len(photo.data),
            width=photo.width,
            height=photo.height,
        )
        session.add(row)
        await session.flush()
    except Exception:
        await storage.delete(key)
        raise
    return row, old_key


async def commit_or_discard(session: AsyncSession, storage: Storage, new_key: str) -> None:
    """Commit a new photo's row; if that fails, the stored object must not outlive it."""
    try:
        await session.commit()
    except Exception:
        await storage.delete(new_key)
        raise


async def remove_photo(session: AsyncSession, user: User) -> str | None:
    photo = await current_photo(session, user.id)
    if photo is None:
        return None
    photo.deleted_at = utcnow()
    await session.flush()
    return photo.storage_key


async def discard(storage: Storage, key: str | None) -> None:
    """Deletes a retired object. A failure leaves an unreferenced object, never a broken profile."""
    if key is None:
        return
    try:
        await storage.delete(key)
    except Exception:  # pragma: no cover - storage outage; the row is already retired
        log.warning("could not delete a retired photo object")
