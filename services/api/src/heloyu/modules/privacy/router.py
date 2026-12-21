import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import EligibleAccount
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session, get_sessionmaker
from heloyu.infrastructure.storage import Storage, get_storage
from heloyu.integrations.auth_provider import GoTrueClient, get_auth_provider
from heloyu.modules.accounts.models import ConsentKind
from heloyu.modules.privacy import service as privacy
from heloyu.modules.privacy.schemas import ConsentOut, DeletionIn, DeletionOut, ExportLinkOut, ExportOut

router = APIRouter(
    tags=["privacy"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429)}
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
StorageDep = Annotated[Storage, Depends(get_storage)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.get("/v1/me/consents")
async def my_consents(principal: EligibleAccount, session: Session) -> list[ConsentOut]:
    """Every consent and attestation given, with when it was withdrawn."""
    return await privacy.consents(session, principal.user)


@router.post("/v1/me/consents/{kind}/revoke")
async def revoke_consent(kind: ConsentKind, principal: EligibleAccount, session: Session) -> list[ConsentOut]:
    result = await privacy.revoke_consent(session, principal.user, kind)
    await session.commit()
    return result


async def _build(export_id: uuid.UUID, email: str | None) -> None:
    """Runs after the response; the hourly sweep is not needed for it, but a crash here leaves the export
    pending, and asking again returns it (a later build picks it up)."""
    async with get_sessionmaker()() as session:
        await privacy.process_export(session, get_storage(), get_settings(), export_id, email)


@router.post("/v1/me/export", status_code=status.HTTP_202_ACCEPTED)
async def request_export(
    principal: EligibleAccount, session: Session, redis: RedisClient, background: BackgroundTasks
) -> ExportOut:
    """Starts building a copy of the person's data. Asking again while it's being built returns it."""
    export, created = await privacy.request_export(session, redis, principal.user)
    await session.commit()
    if created or export.status == "pending":
        background.add_task(_build, export.id, principal.claims.email)
    return privacy.export_out(export)


@router.get("/v1/me/export")
async def my_export(principal: EligibleAccount, session: Session) -> ExportOut:
    return privacy.export_out(await privacy.current_export(session, principal.user.id))


@router.post("/v1/me/export/link")
async def export_link(principal: EligibleAccount, session: Session, settings: SettingsDep) -> ExportLinkOut:
    result = await privacy.export_link(session, principal.user, settings)
    await session.commit()
    return result


@router.get(
    "/v1/exports/{token}",
    response_class=Response,
    responses={200: {"content": {"application/zip": {}}, "description": "The archive."}},
)
async def download_export(
    token: Annotated[str, Path(min_length=20, max_length=100)], session: Session, storage: StorageDep
) -> Response:
    """Opened in a browser, so it carries no bearer token: the one-time link is the authorisation, and it
    is created only for the signed-in owner (`POST /v1/me/export/link`)."""
    content, export = await privacy.download(session, storage, token)
    await session.commit()
    return Response(
        content,
        media_type=privacy.EXPORT_CONTENT_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="heloyu-data-{export.requested_at:%Y-%m-%d}.zip"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/v1/me/deletion")
async def my_deletion(principal: EligibleAccount, session: Session) -> DeletionOut:
    return privacy.deletion_out(await privacy.scheduled_deletion(session, principal.user.id))


@router.post("/v1/me/deletion", status_code=status.HTTP_202_ACCEPTED)
async def request_deletion(
    data: DeletionIn,
    principal: EligibleAccount,
    session: Session,
    redis: RedisClient,
    provider: Annotated[GoTrueClient, Depends(get_auth_provider)],
    settings: SettingsDep,
) -> DeletionOut:
    """Deletes the account after the grace period (14 days, a proposal pending legal review). All
    sessions end now; signing in again during the grace period lets the person cancel."""
    deletion = await privacy.request_deletion(
        session, redis, provider, settings, principal.user, principal.access_token
    )
    await session.commit()
    return privacy.deletion_out(deletion)


@router.delete("/v1/me/deletion", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_deletion(principal: EligibleAccount, session: Session) -> Response:
    await privacy.cancel_deletion(session, principal.user)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
