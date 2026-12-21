"""A stored photo object never outlives a failed database change (no orphaned private images)."""

import io
import uuid
from typing import Any, cast

import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.infrastructure.storage import Storage
from heloyu.modules.accounts.models import User
from heloyu.modules.media import service as media

LIMIT = 5 * 1024 * 1024


class FakeStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = data

    async def get(self, key: str) -> bytes | None:
        return self.objects.get(key)

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)


class FailingSession:
    """No current photo; the flush or the commit fails as a database outage would."""

    def __init__(self, *, flush_fails: bool = False, commit_fails: bool = False) -> None:
        self.flush_fails = flush_fails
        self.commit_fails = commit_fails

    async def scalar(self, *_: Any) -> None:
        return None

    def add(self, _: object) -> None:
        return None

    async def flush(self) -> None:
        if self.flush_fails:
            raise RuntimeError("database down")

    async def commit(self) -> None:
        if self.commit_fails:
            raise RuntimeError("database down")


def png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (4, 4), "orange").save(out, "PNG")
    return out.getvalue()


def user() -> User:
    return User(id=uuid.uuid4(), auth_subject=uuid.uuid4(), status="active", language="en")


async def test_a_failed_flush_deletes_the_new_object() -> None:
    storage = FakeStorage()
    session = cast(AsyncSession, FailingSession(flush_fails=True))
    with pytest.raises(RuntimeError):
        await media.replace_photo(session, cast(Storage, storage), user(), png(), LIMIT)
    assert storage.objects == {}


async def test_a_failed_commit_deletes_the_new_object() -> None:
    storage = FakeStorage()
    session = cast(AsyncSession, FailingSession(commit_fails=True))
    row, old_key = await media.replace_photo(session, cast(Storage, storage), user(), png(), LIMIT)
    assert old_key is None
    assert list(storage.objects) == [row.storage_key]
    with pytest.raises(RuntimeError):
        await media.commit_or_discard(session, cast(Storage, storage), row.storage_key)
    assert storage.objects == {}


async def test_a_successful_commit_keeps_the_object() -> None:
    storage = FakeStorage()
    session = cast(AsyncSession, FailingSession())
    row, _ = await media.replace_photo(session, cast(Storage, storage), user(), png(), LIMIT)
    await media.commit_or_discard(session, cast(Storage, storage), row.storage_key)
    assert row.storage_key in storage.objects
