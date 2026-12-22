"""Profile photos against the real test services, including private S3 storage (Phase 3.6, ACC-04).

Acceptance: an eligible person can set, replace and remove one optional photo; it is cleaned (upright, at
most 1080 px, no metadata) before it is stored; only its owner can fetch it, with no shared caching; anything
but a real JPEG/PNG/WebP, an empty or too-large upload is refused with a named reason; replacing or removing
deletes the old object from storage; nobody signed out or not yet eligible can use any of it.
"""

import io
import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.infrastructure.storage import get_storage
from heloyu.modules.media.models import MediaObject
from tests.support.accounts import bearer, new_email, register_and_verify
from tests.support.oauth import browser_sign_in

pytestmark = [pytest.mark.integration, pytest.mark.covers("media", "profiles")]


def jpeg(width: int = 640, height: int = 480, *, gps: bool = False) -> bytes:
    exif = Image.Exif()
    if gps:
        exif[0x0112] = 6
        gps_ifd = exif.get_ifd(0x8825)
        gps_ifd[1] = "N"
        gps_ifd[2] = (53.0, 20.0, 0.0)
    out = io.BytesIO()
    Image.new("RGB", (width, height), (30, 140, 90)).save(out, "JPEG", exif=exif)
    return out.getvalue()


async def upload(api: AsyncClient, session: dict[str, Any], data: bytes, name: str = "me.jpg") -> Any:
    return await api.put("/v1/me/photo", files={"photo": (name, data, "image/jpeg")}, headers=bearer(session))


async def keys_of(engine: AsyncEngine, user_id: uuid.UUID) -> list[tuple[str, bool]]:
    async with AsyncSession(engine) as check:
        rows = (await check.scalars(select(MediaObject).where(MediaObject.owner_id == user_id))).all()
    return sorted((row.storage_key, row.deleted_at is None) for row in rows)


async def test_a_photo_is_cleaned_stored_privately_and_served_only_to_its_owner(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await register_and_verify(api)
    response = await upload(api, session, jpeg(2400, 1200, gps=True))
    assert response.status_code == 200, response.text
    assert (response.json()["width"], response.json()["height"]) == (540, 1080)  # upright, scaled

    fetched = await api.get("/v1/me/photo", headers=bearer(session))
    assert fetched.status_code == 200
    assert fetched.headers["content-type"] == "image/webp"
    assert fetched.headers["cache-control"] == "private, no-store"
    assert fetched.headers["x-content-type-options"] == "nosniff"
    with Image.open(io.BytesIO(fetched.content)) as served:
        assert served.format == "WEBP"
        assert not served.getexif()  # no GPS position, no camera details

    profile = await api.get("/v1/me/profile", headers=bearer(session))
    assert profile.json()["photo"]["width"] == 540
    assert "photos/" not in profile.text  # the storage key never leaves the API

    other = await register_and_verify(api)
    assert (await api.get("/v1/me/photo", headers=bearer(other))).status_code == 404  # only their own


async def test_replacing_and_removing_delete_the_old_object(api: AsyncClient, engine: AsyncEngine) -> None:
    session = await register_and_verify(api)
    user_id = uuid.UUID(session["account"]["id"])
    storage = get_storage()
    await upload(api, session, jpeg())
    stored = await keys_of(engine, user_id)
    assert [live for _, live in stored] == [True]
    first = stored[0][0]
    assert await storage.get(first) is not None

    assert (await upload(api, session, jpeg(300, 300))).status_code == 200
    keys = await keys_of(engine, user_id)
    current = next(key for key, live in keys if live)
    assert (first, False) in keys
    assert current != first
    assert await storage.get(first) is None  # the old bytes are gone
    assert await storage.get(current) is not None

    assert (await api.delete("/v1/me/photo", headers=bearer(session))).status_code == 204
    assert await storage.get(current) is None
    assert (await api.get("/v1/me/photo", headers=bearer(session))).status_code == 404
    assert (await api.get("/v1/me/profile", headers=bearer(session))).json()["photo"] is None
    assert (await api.delete("/v1/me/photo", headers=bearer(session))).status_code == 204  # nothing to remove


@pytest.mark.parametrize(
    ("data", "name", "reason"),
    [
        (b"", "empty.jpg", "empty"),
        (b"GIF89a" + b"\x00" * 64, "cat.gif", "unreadable"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "me.jpg", "unreadable"),
    ],
)
async def test_anything_but_a_real_photo_is_refused(
    api: AsyncClient, data: bytes, name: str, reason: str
) -> None:
    session = await register_and_verify(api)
    response = await upload(api, session, data, name)
    assert response.status_code == 422
    assert response.json()["error"]["fields"] == {"photo": [reason]}


async def test_a_too_large_upload_is_refused_before_it_is_read(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    response = await upload(api, session, b"\xff" * (5 * 1024 * 1024 + 70 * 1024))
    assert (response.status_code, response.json()["error"]["code"]) == (413, "too_large")


async def test_a_missing_file_is_a_validation_error(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    response = await api.put("/v1/me/photo", data={"photo": "not a file"}, headers=bearer(session))
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path"), [("PUT", "/v1/me/photo"), ("GET", "/v1/me/photo"), ("DELETE", "/v1/me/photo")]
)
async def test_photos_need_an_eligible_signed_in_account(api: AsyncClient, method: str, path: str) -> None:
    files = {"photo": ("me.jpg", jpeg(), "image/jpeg")} if method == "PUT" else None
    assert (await api.request(method, path, files=files)).status_code == 401
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": new_email("pending"), "email_verified": True}
    )
    exchanged = await api.post(
        "/v1/auth/oauth/exchange",
        json={"auth_code": result.code, "code_verifier": result.verifier, "language": "en"},
    )
    refused = await api.request(method, path, files=files, headers=bearer(exchanged.json()))
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "eligibility_required")
