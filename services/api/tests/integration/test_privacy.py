"""Consents, data export, account deletion and the retention sweep against the real test services (3.7).

Acceptance: the person sees every consent they gave and can withdraw optional ones (never the ones using
Heloyu rests on); an export is built once per request, holds their data (not others', not secrets), is
downloaded through a one-time, short-lived link and expires; deletion ends every session at once, can be
cancelled during the grace period, and then removes their data, photo and auth account while safety
records stay pseudonymised; the sweep applies every retention rule; only the owner can do any of it.
"""

import io
import json
import uuid
import zipfile
from datetime import timedelta

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.core.config import Settings
from heloyu.infrastructure.models import utcnow
from heloyu.infrastructure.storage import get_storage
from heloyu.modules.accounts.models import AccountStatus, ConsentRecord, User
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.media.models import MediaObject
from heloyu.modules.privacy import service as privacy
from heloyu.modules.privacy.models import AccountDeletion, DataExport
from heloyu.modules.profiles.models import Profile
from heloyu.modules.safety import service as safety
from heloyu.modules.safety.models import Block, CaseStatus, ModerationCase, Report, ReportCategory
from tests.support.accounts import PASSWORD, bearer
from tests.support.onboarding import onboarded
from tests.support.privacy import sweep

pytestmark = [pytest.mark.integration, pytest.mark.covers("privacy")]


def png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (8, 8), "teal").save(out, "PNG")
    return out.getvalue()


# --- consents -------------------------------------------------------------------------------------
async def test_consent_history_and_withdrawing_optional_ones(api: AsyncClient) -> None:
    session = await onboarded(api)
    assert (
        await api.patch("/v1/me/settings", json={"spark": True}, headers=bearer(session))
    ).status_code == 200
    history = (await api.get("/v1/me/consents", headers=bearer(session))).json()
    kinds = {(c["kind"], c["optional"]) for c in history}
    assert {("terms", False), ("privacy", False), ("adult_attestation", False), ("ai_assist", True)} <= kinds

    revoked = await api.post("/v1/me/consents/ai_assist/revoke", headers=bearer(session))
    assert revoked.status_code == 200
    assert all(c["revoked_at"] for c in revoked.json() if c["kind"] == "ai_assist")
    assert (await api.get("/v1/me/settings", headers=bearer(session))).json()["spark"] is False
    again = await api.post("/v1/me/consents/ai_assist/revoke", headers=bearer(session))
    assert again.status_code == 200  # nothing left to withdraw: no change

    for core in ("terms", "privacy", "community_rules", "adult_attestation"):
        refused = await api.post(f"/v1/me/consents/{core}/revoke", headers=bearer(session))
        assert (refused.status_code, refused.json()["error"]["code"]) == (409, "core_consent")
    assert (await api.post("/v1/me/consents/marketing/revoke", headers=bearer(session))).status_code == 422


async def test_withdrawing_never_records_a_time_before_the_grant(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    """Regression: on a WSL2 host the clock stepped back about a second between opting in and withdrawing,
    and the revocation broke the `revoked_after_granted` check with a 500."""
    session = await onboarded(api)
    assert (
        await api.put(
            "/v1/me/ai-profile/notice",
            json={"version": "introductions-2", "enabled": True},
            headers=bearer(session),
        )
    ).status_code == 200
    user_id = uuid.UUID(session["account"]["id"])
    ahead = utcnow() + timedelta(seconds=5)  # as if the grant's clock had run ahead of the revocation's
    async with AsyncSession(engine) as db:
        record = await db.scalar(
            select(ConsentRecord).where(
                ConsentRecord.user_id == user_id,
                ConsentRecord.kind == "ai_profile",
                ConsentRecord.revoked_at.is_(None),
            )
        )
        assert record is not None
        grant_id = record.id
        record.granted_at = ahead
        await db.commit()
    revoked = await api.post("/v1/me/consents/ai_profile/revoke", headers=bearer(session))
    assert revoked.status_code == 200, revoked.text
    async with AsyncSession(engine) as db:
        record = await db.scalar(
            select(ConsentRecord).where(
                ConsentRecord.id == grant_id,
                ConsentRecord.user_id == user_id,
                ConsentRecord.kind == "ai_profile",
            )
        )
        assert record is not None
        assert record.revoked_at == record.granted_at
    # The same through the AI choice itself.
    again = await api.put(
        "/v1/me/ai-profile/notice",
        json={"version": "introductions-2", "enabled": True},
        headers=bearer(session),
    )
    assert again.status_code == 200
    async with AsyncSession(engine) as db:
        latest = await db.scalar(
            select(ConsentRecord)
            .where(ConsentRecord.user_id == user_id, ConsentRecord.revoked_at.is_(None))
            .where(ConsentRecord.kind == "ai_profile")
        )
        assert latest is not None
        latest.granted_at = utcnow() + timedelta(seconds=5)
        await db.commit()
    off = await api.put(
        "/v1/me/ai-profile/notice",
        json={"version": "introductions-2", "enabled": False},
        headers=bearer(session),
    )
    assert off.status_code == 200, off.text
    assert off.json()["consent"] is False


# --- export ---------------------------------------------------------------------------------------
async def test_an_export_holds_the_persons_data_and_downloads_once(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await onboarded(api)
    upload = await api.put(
        "/v1/me/photo", files={"photo": ("me.png", png(), "image/png")}, headers=bearer(session)
    )
    assert upload.status_code == 200
    # Regression: settings hold times of day (quiet hours), which once made every such export fail.
    quiet = {"quiet_hours": {"enabled": True, "start": "23:30", "end": "07:00"}}
    assert (await api.patch("/v1/me/settings", json=quiet, headers=bearer(session))).status_code == 200
    assert (await api.get("/v1/me/export", headers=bearer(session))).json()["status"] == "none"
    requested = await api.post("/v1/me/export", headers=bearer(session))
    assert requested.status_code == 202
    status = (await api.get("/v1/me/export", headers=bearer(session))).json()
    assert status["status"] == "ready"  # built after the response
    repeat = await api.post("/v1/me/export", headers=bearer(session))
    assert repeat.json()["requested_at"] == status["requested_at"]  # the same export, not a new one

    link = await api.post("/v1/me/export/link", headers=bearer(session))
    assert link.status_code == 200
    path = link.json()["path"]
    download = await api.get(path)  # a browser: no bearer token
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/zip"
    assert download.headers["cache-control"] == "private, no-store"
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        names = set(archive.namelist())
        data = json.loads(archive.read("heloyu-data.json"))
        photo = archive.read("profile-photo.webp")
    assert names == {"heloyu-data.json", "profile-photo.webp"}
    assert photo[8:12] == b"WEBP"
    assert data["account"]["email"] == session["email"]
    assert data["profiles"][0]["display_name"] == "Lina"
    assert data["media_objects"][0]["width"] == 8
    assert data["user_settings"][0]["quiet_start"] == "23:30:00"
    text = json.dumps(data)
    for secret in ("storage_key", "email_hash", "link_hash", PASSWORD):
        assert secret not in text
    assert "data_exports" not in data

    assert (await api.get(path)).status_code == 404  # one use
    assert (await api.get("/v1/exports/" + "x" * 43)).status_code == 404
    async with AsyncSession(engine) as db:
        actions = set(
            await db.scalars(
                select(AuditEvent.action).where(AuditEvent.actor_id == uuid.UUID(session["account"]["id"]))
            )
        )
    assert {"privacy.export_requested", "privacy.export_downloaded"} <= actions


async def test_export_links_need_a_ready_export_and_expire(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    session = await onboarded(api)
    early = await api.post("/v1/me/export/link", headers=bearer(session))
    assert (early.status_code, early.json()["error"]["code"]) == (409, "export_not_ready")
    await api.post("/v1/me/export", headers=bearer(session))
    path = (await api.post("/v1/me/export/link", headers=bearer(session))).json()["path"]
    replaced = (await api.post("/v1/me/export/link", headers=bearer(session))).json()["path"]
    assert (await api.get(path)).status_code == 404  # a new link replaces the old one
    async with AsyncSession(engine) as db:  # the link's time runs out
        export = await db.scalar(
            select(DataExport).where(DataExport.user_id == uuid.UUID(session["account"]["id"]))
        )
        assert export is not None
        # Margins of minutes, not seconds: this WSL2 host's wall clock was seen stepping back by 5.7 s.
        export.link_expires_at = utcnow() - timedelta(minutes=10)
        await db.commit()
    assert (await api.get(replaced)).status_code == 404

    # The export itself expires after its time (24 h): the sweep deletes the stored archive.
    async with AsyncSession(engine) as db:
        export = await db.scalar(
            select(DataExport).where(DataExport.user_id == uuid.UUID(session["account"]["id"]))
        )
        assert export is not None
        assert export.storage_key
        key = export.storage_key
    done = await sweep(
        engine, test_settings, now=utcnow() + timedelta(hours=test_settings.export_ttl_hours, minutes=10)
    )
    assert done["exports_expired"] >= 1
    assert await get_storage().get(key) is None
    assert (await api.get("/v1/me/export", headers=bearer(session))).json()["status"] == "expired"
    assert (
        await api.post("/v1/me/export", headers=bearer(session))
    ).status_code == 202  # a new one can start


# --- deletion -------------------------------------------------------------------------------------
async def test_deletion_ends_sessions_and_can_be_cancelled(api: AsyncClient) -> None:
    session = await onboarded(api)
    refused = await api.post("/v1/me/deletion", json={"confirm": False}, headers=bearer(session))
    assert refused.status_code == 422
    requested = await api.post("/v1/me/deletion", json={"confirm": True}, headers=bearer(session))
    assert requested.status_code == 202
    assert requested.json()["scheduled_for"]
    gone = await api.get("/v1/me", headers=bearer(session))
    assert (gone.status_code, gone.json()["error"]["code"]) == (401, "session_revoked")
    refresh = await api.post("/v1/auth/refresh", json={"refresh_token": session["refresh_token"]})
    assert refresh.status_code == 401  # refresh tokens ended too

    again = (
        await api.post("/v1/auth/sign-in", json={"email": session["email"], "password": PASSWORD})
    ).json()
    assert again["account"]["status"] == "deletion_pending"
    blocked = await api.get("/v1/me/blocks", headers=bearer(again))
    assert blocked.status_code == 200  # reading their own data still works during the grace period
    talk = await api.post(
        "/v1/reports", json={"user_id": str(uuid.uuid4()), "category": "spam"}, headers=bearer(again)
    )
    assert (talk.status_code, talk.json()["error"]["code"]) == (403, "deletion_pending")
    assert (await api.get("/v1/me/deletion", headers=bearer(again))).json()["scheduled_for"]
    twice = await api.post("/v1/me/deletion", json={"confirm": True}, headers=bearer(again))
    assert (twice.status_code, twice.json()["error"]["code"]) == (409, "cannot_delete_now")

    assert (await api.delete("/v1/me/deletion", headers=bearer(again))).status_code == 204
    assert (await api.get("/v1/me", headers=bearer(again))).json()["status"] == "active"
    assert (await api.get("/v1/me/deletion", headers=bearer(again))).json()["scheduled_for"] is None
    none = await api.delete("/v1/me/deletion", headers=bearer(again))
    assert (none.status_code, none.json()["error"]["code"]) == (409, "no_deletion_scheduled")


async def test_completed_deletion_removes_personal_data_and_keeps_safety_records_pseudonymous(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    session, other = await onboarded(api), await onboarded(api)
    user_id, other_id = uuid.UUID(session["account"]["id"]), uuid.UUID(other["account"]["id"])
    await api.put("/v1/me/photo", files={"photo": ("me.png", png(), "image/png")}, headers=bearer(session))
    maya = (await api.post("/v1/dev/fictional-people", headers=bearer(session))).json()[0]
    report = await api.post(
        "/v1/reports",
        json={
            "user_id": maya["user_id"],
            "category": "scam",
            "details": "asked for money",
            "also_block": True,
        },
        headers=bearer(session),
    )
    assert report.status_code == 201
    await api.post(
        "/v1/blocks", json={"user_id": str(user_id)}, headers=bearer(other)
    )  # someone blocked them
    await api.post("/v1/me/export", headers=bearer(session))
    async with AsyncSession(engine) as db:
        photo_key = await db.scalar(select(MediaObject.storage_key).where(MediaObject.owner_id == user_id))
        export_key = await db.scalar(select(DataExport.storage_key).where(DataExport.user_id == user_id))
    assert photo_key
    assert export_key

    await api.post("/v1/me/deletion", json={"confirm": True}, headers=bearer(session))
    early = await sweep(engine, test_settings)
    assert early["deletions_completed"] == 0  # still in the grace period
    later = utcnow() + timedelta(days=test_settings.deletion_grace_days, minutes=1)
    assert (await sweep(engine, test_settings, now=later))["deletions_completed"] >= 1

    async with AsyncSession(engine) as db:
        user = await db.get(User, user_id)
        assert user is not None
        assert (user.status, user.date_of_birth) == (AccountStatus.DELETED, None)
        assert await db.get(Profile, user_id) is None
        assert (
            await db.scalar(
                select(func.count()).select_from(MediaObject).where(MediaObject.owner_id == user_id)
            )
            == 0
        )
        blocks = await db.scalar(
            select(func.count())
            .select_from(Block)
            .where((Block.blocker_id == user_id) | (Block.blocked_id == user_id))
        )
        assert blocks == 0
        kept = (await db.scalars(select(Report).where(Report.reporter_id == user_id))).all()
        assert [(r.category, r.details) for r in kept] == [("scam", None)]  # the fact stays, their words go
        deletion = await db.scalar(select(AccountDeletion).where(AccountDeletion.user_id == user_id))
        assert deletion is not None
        assert deletion.status == "completed"
        assert other_id  # the other person's account is untouched
        assert (await db.get(User, other_id)).status == AccountStatus.ACTIVE  # type: ignore[union-attr]
    assert await get_storage().get(photo_key) is None
    assert await get_storage().get(export_key) is None
    sign_in = await api.post("/v1/auth/sign-in", json={"email": session["email"], "password": PASSWORD})
    assert sign_in.status_code == 401  # the auth account is gone too


async def test_a_deletion_waits_while_the_auth_server_is_down(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings, free_port: int
) -> None:
    from heloyu.integrations.auth_provider import GoTrueClient

    session = await onboarded(api)
    await api.post("/v1/me/deletion", json={"confirm": True}, headers=bearer(session))
    down = GoTrueClient(test_settings.model_copy(update={"auth_url": f"http://127.0.0.1:{free_port}"}))
    async with AsyncSession(engine, expire_on_commit=False) as db:
        deletion = await db.scalar(
            select(AccountDeletion).where(AccountDeletion.user_id == uuid.UUID(session["account"]["id"]))
        )
        assert deletion is not None
        assert await privacy.complete_deletion(db, get_storage(), down, deletion) is False
    await down.aclose()
    async with AsyncSession(engine) as db:
        user = await db.get(User, uuid.UUID(session["account"]["id"]))
        assert user is not None
        assert user.status == AccountStatus.DELETION_PENDING


# --- retention sweep ------------------------------------------------------------------------------
async def test_the_sweep_removes_old_closed_cases_old_audit_events_and_ends_restrictions(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    session = await onboarded(api)
    maya = (await api.post("/v1/dev/fictional-people", headers=bearer(session))).json()[0]
    await api.post(
        "/v1/reports",
        json={"user_id": maya["user_id"], "category": "spam", "details": "links"},
        headers=bearer(session),
    )
    async with AsyncSession(engine, expire_on_commit=False) as db:
        case = await db.scalar(
            select(ModerationCase).where(ModerationCase.subject_id == uuid.UUID(maya["user_id"]))
        )
        assert case is not None
        for target in (CaseStatus.DISMISSED, CaseStatus.CLOSED):
            await safety.move_case(db, case, target, actor_id=uuid.uuid4(), resolution="not a breach")
        user = await db.get(User, uuid.UUID(session["account"]["id"]))
        assert user is not None
        await safety.restrict(
            db,
            user,
            reason=ReportCategory.SPAM,
            message=None,
            ends_at=utcnow() + timedelta(days=1),
            staff_id=None,
        )
        await db.commit()
        case_id = case.id
    soon = utcnow() + timedelta(days=test_settings.safety_record_retention_days - 1)
    assert (await sweep(engine, test_settings, now=soon))["restrictions_lifted"] >= 1  # its end has passed
    async with AsyncSession(engine) as db:  # still within the retention period: kept
        assert await db.get(ModerationCase, case_id) is not None
    far = utcnow() + timedelta(days=test_settings.safety_record_retention_days + 1)
    done = await sweep(engine, test_settings, now=far)
    assert done["cases_removed"] >= 1
    assert done["restrictions_removed"] >= 1  # lifted (now) longer ago than the retention period
    assert done["audit_events_removed"] >= 1
    async with AsyncSession(engine) as db:
        assert await db.get(ModerationCase, case_id) is None
        assert await db.scalar(select(func.count()).select_from(Report).where(Report.case_id == case_id)) == 0
        user = await db.get(User, uuid.UUID(session["account"]["id"]))
        assert user is not None
        assert user.status == AccountStatus.ACTIVE


# --- permissions ----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/v1/me/consents"),
        ("post", "/v1/me/consents/ai_assist/revoke"),
        ("post", "/v1/me/export"),
        ("get", "/v1/me/export"),
        ("post", "/v1/me/export/link"),
        ("get", "/v1/me/deletion"),
        ("post", "/v1/me/deletion"),
        ("delete", "/v1/me/deletion"),
    ],
)
async def test_privacy_routes_need_a_signed_in_account(api: AsyncClient, method: str, path: str) -> None:
    assert (await api.request(method, path, json={})).status_code == 401


async def test_exports_are_rate_limited(api: AsyncClient, engine: AsyncEngine) -> None:
    session = await onboarded(api)
    codes = []
    for _ in range(privacy.EXPORTS.limit + 1):
        codes.append((await api.post("/v1/me/export", headers=bearer(session))).status_code)
        async with AsyncSession(engine) as db:  # finish the current one so the next request is new
            export = await db.scalar(
                select(DataExport).where(
                    DataExport.user_id == uuid.UUID(session["account"]["id"]), DataExport.status == "ready"
                )
            )
            if export is not None:
                export.status = "expired"
                await db.commit()
    assert codes[-1] == 429
    assert set(codes[:-1]) == {202}
