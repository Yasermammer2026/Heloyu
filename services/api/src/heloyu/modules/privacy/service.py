"""Consents, data export, account deletion and the retention sweep (SAF-07, SAF-08, DATA-03).

Retention periods are development proposals pending legal review; all are settings."""

import contextlib
import hashlib
import io
import json
import logging
import secrets
import uuid
import zipfile
from datetime import date, datetime, time, timedelta
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import revoke_all_sessions
from heloyu.core.config import Settings
from heloyu.core.errors import AppError, not_found
from heloyu.infrastructure.models import utcnow
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.infrastructure.storage import Storage
from heloyu.integrations.auth_provider import (
    AuthProviderError,
    AuthProviderUnavailableError,
    GoTrueClient,
)
from heloyu.modules.accounts.models import AccountStatus, ConsentKind, ConsentRecord, User
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.audit.service import record
from heloyu.modules.introductions import service as introductions
from heloyu.modules.media.models import MediaObject
from heloyu.modules.privacy.inventory import ABOUT_THEM, OWNED
from heloyu.modules.privacy.models import AccountDeletion, DataExport, DeletionStatus, ExportStatus
from heloyu.modules.privacy.schemas import ConsentOut, DeletionOut, ExportLinkOut, ExportOut
from heloyu.modules.safety import service as safety
from heloyu.modules.safety.models import CaseStatus, ModerationCase, Report, Restriction

logger = logging.getLogger("heloyu.privacy")

OPTIONAL_CONSENTS = frozenset({ConsentKind.AI_ASSIST, ConsentKind.AI_PROFILE, ConsentKind.WAITLIST_CONTACT})
EXPORTS = Limit("data_export", 3, 24 * 3600)
EXPORT_CONTENT_TYPE = "application/zip"
DELETABLE = frozenset({AccountStatus.ONBOARDING, AccountStatus.ACTIVE, AccountStatus.PENDING_ELIGIBILITY})


def conflict(code: str, message: str) -> AppError:
    return AppError(409, code, message)


# --- consents -------------------------------------------------------------------------------------
async def consents(session: AsyncSession, user: User) -> list[ConsentOut]:
    rows = await session.scalars(
        select(ConsentRecord)
        .where(ConsentRecord.user_id == user.id)
        .order_by(ConsentRecord.granted_at.desc())
    )
    return [
        ConsentOut(
            kind=ConsentKind(row.kind),
            version=row.document_version,
            source=row.source,
            granted_at=row.granted_at,
            revoked_at=row.revoked_at,
            optional=ConsentKind(row.kind) in OPTIONAL_CONSENTS and row.kind != ConsentKind.AI_PROFILE,
        )
        for row in rows
    ]


async def revoke_consent(session: AsyncSession, user: User, kind: ConsentKind) -> list[ConsentOut]:
    """Optional consents stop applying at once, server-side. Terms, privacy, rules and the adult
    attestation are what using Heloyu rests on: leaving them means deleting the account."""
    if kind not in OPTIONAL_CONSENTS:
        raise conflict("core_consent", "This is needed to use Heloyu. To withdraw it, delete your account.")
    now = utcnow()
    result = await session.execute(
        update(ConsentRecord)
        .where(
            ConsentRecord.user_id == user.id, ConsentRecord.kind == kind, ConsentRecord.revoked_at.is_(None)
        )
        # Never before the grant, even if the clock stepped back (seen on WSL2 hosts).
        .values(revoked_at=func.greatest(now, ConsentRecord.granted_at))
    )
    if kind == ConsentKind.AI_PROFILE:  # withdrawing deletes what was derived, at once
        from heloyu.modules.enrichment.service import forget
        from heloyu.modules.introductions.service import withdraw

        await withdraw(session, None, user.id)
        await forget(session, user.id)
    if result.rowcount:  # type: ignore[attr-defined]
        record(
            session,
            f"consent.{kind}_revoked",
            actor_type="user",
            actor_id=user.id,
            subject_type="user",
            subject_id=user.id,
            details={"records": result.rowcount},  # type: ignore[attr-defined]
        )
    await session.flush()
    return await consents(session, user)


# --- export ---------------------------------------------------------------------------------------
def _plain(value: Any) -> Any:
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


async def collect(session: AsyncSession, user: User, email: str | None) -> dict[str, Any]:
    """Everything Heloyu holds about the person, as plain JSON."""
    data: dict[str, Any] = {
        "about": "Your Heloyu data. Times are UTC. Identifiers are Heloyu's internal ids.",
        "generated_at": _plain(utcnow()),
        "account": {
            "id": str(user.id),
            "email": email,
            "status": user.status,
            "language": user.language,
            "date_of_birth": _plain(user.date_of_birth),
            "adult_attested_at": _plain(user.adult_attested_at),
            "onboarded_at": _plain(user.onboarded_at),
            "created_at": _plain(user.created_at),
        },
    }
    for owned in OWNED:
        if not owned.export:
            continue
        table = owned.table
        query = select(table).where(owned.column == user.id)
        if table.name in ("room_members", "introduction_participants"):
            from heloyu.modules.introductions.models import Introduction
            from heloyu.modules.rooms.models import Room

            parent = Room if table.name == "room_members" else Introduction
            key = table.c.room_id if parent is Room else table.c.introduction_id
            query = query.join(parent, parent.id == key).add_columns(
                parent.circle_kind, parent.language_id, parent.second_language_id
            )
        rows = (await session.execute(query)).mappings().all()
        data[table.name] = [
            {
                key: _plain(value)
                for key, value in row.items()
                if key not in owned.exclude and key != owned.owner
            }
            for row in rows
        ]
    return data


async def build_archive(session: AsyncSession, storage: Storage, user: User, email: str | None) -> bytes:
    data = await collect(session, user, email)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("heloyu-data.json", json.dumps(data, ensure_ascii=False, indent=2))
        photo = await session.scalar(
            select(MediaObject).where(MediaObject.owner_id == user.id, MediaObject.deleted_at.is_(None))
        )
        if photo is not None:
            content = await storage.get(photo.storage_key)
            if content is not None:
                archive.writestr("profile-photo.webp", content)
    return out.getvalue()


def export_out(export: DataExport | None) -> ExportOut:
    if export is None:
        return ExportOut(status="none", requested_at=None, ready_at=None, expires_at=None)
    return ExportOut(
        status=ExportStatus(export.status),
        requested_at=export.requested_at,
        ready_at=export.ready_at,
        expires_at=export.expires_at,
    )


async def current_export(session: AsyncSession, user_id: uuid.UUID) -> DataExport | None:
    return await session.scalar(
        select(DataExport)
        .where(DataExport.user_id == user_id)
        .order_by(DataExport.requested_at.desc())
        .limit(1)
    )


async def request_export(session: AsyncSession, redis: Redis, user: User) -> tuple[DataExport, bool]:
    """Asks for an export; repeating the request while one is being built or ready returns that one.
    Returns (export, created)."""
    latest = await current_export(session, user.id)
    if latest is not None and latest.status in (ExportStatus.PENDING, ExportStatus.READY):
        return latest, False
    await enforce(redis, EXPORTS, str(user.id))
    export = DataExport(id=uuid.uuid4(), user_id=user.id, status=ExportStatus.PENDING)
    session.add(export)
    record(
        session,
        "privacy.export_requested",
        actor_type="user",
        actor_id=user.id,
        subject_type="data_export",
        subject_id=export.id,
    )
    await session.flush()
    return export, True


async def process_export(
    session: AsyncSession, storage: Storage, settings: Settings, export_id: uuid.UUID, email: str | None
) -> None:
    """Builds and stores one pending export. Safe to call twice: only a pending export is built."""
    export = await session.get(DataExport, export_id, with_for_update=True)
    if export is None or export.status != ExportStatus.PENDING:
        return
    user = await session.get(User, export.user_id)
    if user is None:  # pragma: no cover - the export row cascades with the user
        return
    key = f"exports/{user.id}/{uuid.uuid4()}.zip"
    try:
        archive = await build_archive(session, storage, user, email)
        await storage.put(key, archive, EXPORT_CONTENT_TYPE)
    except Exception:
        logger.exception("Export %s failed", export.id)
        export.status = ExportStatus.FAILED
        await session.commit()
        return
    now = utcnow()
    export.status = ExportStatus.READY
    export.storage_key = key
    export.size_bytes = len(archive)
    export.ready_at = now
    export.expires_at = now + timedelta(hours=settings.export_ttl_hours)
    await session.commit()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def export_link(session: AsyncSession, user: User, settings: Settings) -> ExportLinkOut:
    """A new one-time download link for a ready export (replacing any earlier link)."""
    export = await current_export(session, user.id)
    now = utcnow()
    if (
        export is None
        or export.status != ExportStatus.READY
        or (export.expires_at and export.expires_at <= now)
    ):
        raise conflict("export_not_ready", "Your data isn't ready to download.")
    token = secrets.token_urlsafe(32)
    export.link_hash = _hash(token)
    expires_at = min(now + timedelta(minutes=settings.export_link_minutes), export.expires_at or now)
    export.link_expires_at = expires_at
    await session.flush()
    return ExportLinkOut(path=f"/v1/exports/{token}", expires_at=expires_at)


async def download(session: AsyncSession, storage: Storage, token: str) -> tuple[bytes, DataExport]:
    """The archive for a valid link. A link works once and only while both it and the export last; any
    other token gets the same 404, so links can't be probed."""
    export = await session.scalar(select(DataExport).where(DataExport.link_hash == _hash(token)))
    now = utcnow()
    if (
        export is None
        or export.status != ExportStatus.READY
        or export.storage_key is None
        or export.link_expires_at is None
        or export.link_expires_at <= now
    ):
        raise not_found("download")
    content = await storage.get(export.storage_key)
    if content is None:
        raise not_found("download")
    export.link_hash = None  # one use
    export.link_expires_at = None
    export.downloaded_at = now
    record(
        session,
        "privacy.export_downloaded",
        actor_type="user",
        actor_id=export.user_id,
        subject_type="data_export",
        subject_id=export.id,
    )
    await session.flush()
    return content, export


# --- deletion -------------------------------------------------------------------------------------
async def scheduled_deletion(session: AsyncSession, user_id: uuid.UUID) -> AccountDeletion | None:
    return await session.scalar(
        select(AccountDeletion).where(
            AccountDeletion.user_id == user_id, AccountDeletion.status == DeletionStatus.SCHEDULED
        )
    )


def deletion_out(deletion: AccountDeletion | None) -> DeletionOut:
    return DeletionOut(
        scheduled_for=deletion.scheduled_for if deletion else None,
        requested_at=deletion.requested_at if deletion else None,
    )


async def request_deletion(
    session: AsyncSession,
    redis: Redis,
    provider: GoTrueClient,
    settings: Settings,
    user: User,
    access_token: str,
) -> AccountDeletion:
    """Schedules deletion after the grace period. Every session ends now; signing in again during the
    grace period only offers to cancel."""
    if user.status not in DELETABLE:
        raise conflict("cannot_delete_now", "This account can't be deleted right now.")
    now = utcnow()
    deletion = AccountDeletion(
        id=uuid.uuid4(),
        user_id=user.id,
        previous_status=user.status,
        requested_at=now,
        scheduled_for=now + timedelta(days=settings.deletion_grace_days),
    )
    session.add(deletion)
    user.status = AccountStatus.DELETION_PENDING
    await introductions.withdraw(session, redis, user.id, now)  # open offers end; the others keep their place
    record(
        session,
        "privacy.deletion_requested",
        actor_type="user",
        actor_id=user.id,
        subject_type="user",
        subject_id=user.id,
        details={"scheduled_for": deletion.scheduled_for.isoformat()},
    )
    await session.flush()
    with contextlib.suppress(AuthProviderError):  # already signed out there
        await provider.logout(access_token, "global")  # refresh tokens everywhere
    await revoke_all_sessions(redis, user.auth_subject, settings)  # access tokens, immediately
    return deletion


async def cancel_deletion(session: AsyncSession, user: User) -> None:
    deletion = await scheduled_deletion(session, user.id)
    if deletion is None or user.status != AccountStatus.DELETION_PENDING:
        raise conflict("no_deletion_scheduled", "No deletion is scheduled.")
    deletion.status = DeletionStatus.CANCELLED
    deletion.cancelled_at = utcnow()
    user.status = deletion.previous_status
    record(
        session,
        "privacy.deletion_cancelled",
        actor_type="user",
        actor_id=user.id,
        subject_type="user",
        subject_id=user.id,
    )
    await session.flush()


async def complete_deletion(
    session: AsyncSession, storage: Storage, provider: GoTrueClient, deletion: AccountDeletion
) -> bool:
    """Removes the person's data. Returns False (and changes nothing) if the auth server can't be reached,
    so the next sweep tries again. What stays: an account tombstone (id, status, dates; no personal data),
    the deletion record, safety records linked to the tombstone, and audit events (ids only)."""
    user = await session.get(User, deletion.user_id, with_for_update=True)
    if user is None or user.status != AccountStatus.DELETION_PENDING:  # pragma: no cover - defensive
        return False
    try:
        await provider.delete_user(str(user.auth_subject))
    except AuthProviderUnavailableError:
        logger.warning("Deletion %s postponed: auth server unavailable", deletion.id)
        return False
    except AuthProviderError:
        pass  # already gone at the auth server
    keys = list(
        await session.scalars(select(MediaObject.storage_key).where(MediaObject.owner_id == user.id))
    ) + [
        key
        for key in await session.scalars(
            select(DataExport.storage_key).where(
                DataExport.user_id == user.id, DataExport.storage_key.is_not(None)
            )
        )
        if key
    ]
    await introductions.on_deletion(session, user.id)
    for owned in (*OWNED, *ABOUT_THEM):
        if owned.on_delete == "delete":
            await session.execute(delete(owned.model).where(owned.column == user.id))
    # Free text the person wrote in safety records goes too; the facts (category, dates) stay.
    await session.execute(update(Report).where(Report.reporter_id == user.id).values(details=None))
    await session.execute(update(Restriction).where(Restriction.user_id == user.id).values(message=None))
    user.status = AccountStatus.DELETED
    user.date_of_birth = None
    user.adult_attested_at = None
    deletion.status = DeletionStatus.COMPLETED
    deletion.completed_at = utcnow()
    record(
        session,
        "privacy.deletion_completed",
        actor_type="system",
        subject_type="user",
        subject_id=user.id,
    )
    await session.commit()
    for key in keys:
        try:
            await storage.delete(key)
        except Exception:  # pragma: no cover - storage outage; nothing references the object any more
            logger.warning("Could not delete a stored object of deleted account %s", user.id)
    return True


# --- retention sweep ------------------------------------------------------------------------------
async def sweep(
    session: AsyncSession,
    storage: Storage,
    provider: GoTrueClient,
    settings: Settings,
    now: datetime | None = None,
) -> dict[str, int]:
    """Runs every retention rule once. Idempotent; scheduled hourly by Celery Beat."""
    now = now or utcnow()
    done = {"exports_expired": 0, "deletions_completed": 0, "restrictions_lifted": 0}

    expired = await session.scalars(
        select(DataExport).where(DataExport.status == ExportStatus.READY, DataExport.expires_at <= now)
    )
    for export in list(expired):
        if export.storage_key:
            await storage.delete(export.storage_key)
        export.status = ExportStatus.EXPIRED
        export.storage_key = None
        export.link_hash = None
        export.link_expires_at = None
        done["exports_expired"] += 1
    await session.commit()

    due = await session.scalars(
        select(AccountDeletion).where(
            AccountDeletion.status == DeletionStatus.SCHEDULED, AccountDeletion.scheduled_for <= now
        )
    )
    for deletion in list(due):
        if await complete_deletion(session, storage, provider, deletion):
            done["deletions_completed"] += 1

    ending = await session.scalars(
        select(Restriction).where(Restriction.lifted_at.is_(None), Restriction.ends_at <= now)
    )
    for restriction in list(ending):
        await safety.lift(session, restriction, why="expired")
        done["restrictions_lifted"] += 1
    await session.commit()

    # Closed safety records are kept (pseudonymous) for the retention period after closure, then removed
    # with their reports and history.
    cutoff = now - timedelta(days=settings.safety_record_retention_days)
    removed_cases = await session.execute(
        delete(ModerationCase).where(
            ModerationCase.status == CaseStatus.CLOSED, ModerationCase.closed_at <= cutoff
        )
    )
    done["cases_removed"] = int(removed_cases.rowcount or 0)  # type: ignore[attr-defined]
    removed_restrictions = await session.execute(
        delete(Restriction).where(Restriction.lifted_at.is_not(None), Restriction.lifted_at <= cutoff)
    )  # appeals go with them
    done["restrictions_removed"] = int(removed_restrictions.rowcount or 0)  # type: ignore[attr-defined]

    audit_cutoff = now - timedelta(days=settings.audit_retention_days)
    removed = await session.execute(delete(AuditEvent).where(AuditEvent.occurred_at <= audit_cutoff))
    done["audit_events_removed"] = int(removed.rowcount or 0)  # type: ignore[attr-defined]
    await session.commit()
    return done
