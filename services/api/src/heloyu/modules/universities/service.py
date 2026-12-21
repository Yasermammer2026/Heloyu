"""Campus Connect (ACC-07, LAN-05, SAF-05).

A membership proves only that the person read a code sent to a university address. The address is used
to send that one e-mail and is never stored; a keyed hash keeps one address to one active account.
Codes live in Redis (hashed, short-lived, limited attempts)."""

import hashlib
import hmac
import json
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from email_validator import EmailNotValidError, validate_email
from redis.asyncio import Redis
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.config import Settings
from heloyu.core.errors import AppError
from heloyu.infrastructure.email import OutgoingEmail
from heloyu.modules.accounts.models import User
from heloyu.modules.audit.service import record
from heloyu.modules.auth import emails
from heloyu.modules.universities.models import (
    InviteAttribution,
    University,
    UniversityDomain,
    UniversityInvite,
    UniversityMembership,
    UniversityStatus,
)
from heloyu.modules.universities.schemas import (
    AttributionOut,
    CampusOut,
    InviteOut,
    MembershipOut,
    UniversityOut,
)


def _now() -> datetime:
    return datetime.now(UTC)


def university_out(university: University) -> UniversityOut:
    return UniversityOut(
        id=str(university.id),
        name=university.name,
        short_name=university.short_name,
        city=university.city,
        country=university.country,
    )


def normalise_email(raw: str) -> tuple[str, str]:
    """(address, domain), lower-cased; refuses anything that isn't a plausible address."""
    try:
        checked = validate_email(raw.strip(), check_deliverability=False)
    except EmailNotValidError as error:
        raise AppError(
            422, "validation_failed", "Enter an email address.", fields={"email": ["invalid"]}
        ) from error
    address = checked.normalized.lower()
    return address, checked.ascii_domain.lower()


def _domain_candidates(domain: str) -> list[str]:
    """mail.kestrel.example → [mail.kestrel.example, kestrel.example] (never the bare TLD)."""
    labels = domain.split(".")
    return [".".join(labels[index:]) for index in range(len(labels) - 1)]


async def university_for_domain(session: AsyncSession, domain: str) -> University | None:
    """The active university that issues this domain or a parent of it; the most specific match wins."""
    candidates = _domain_candidates(domain)
    if not candidates:
        return None
    rows = await session.execute(
        select(UniversityDomain.domain, University)
        .join(University, University.id == UniversityDomain.university_id)
        .where(UniversityDomain.domain.in_(candidates), University.status == UniversityStatus.ACTIVE)
    )
    matches = sorted(rows.all(), key=lambda row: len(row[0]), reverse=True)
    return matches[0][1] if matches else None


def _keyed(settings: Settings, purpose: str, value: str) -> str:
    key = settings.campus_hash_key.get_secret_value().encode()
    return hmac.new(key, f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def _pending_key(user_id: uuid.UUID) -> str:
    return f"campus:pending:{user_id}"


# --- invites -------------------------------------------------------------------------------------
def _invite_valid(invite: UniversityInvite, university: University) -> bool:
    now = _now()
    return (
        invite.revoked_at is None
        and (invite.expires_at is None or invite.expires_at > now)
        and university.status == UniversityStatus.ACTIVE
    )


async def _invite(session: AsyncSession, slug: str) -> tuple[UniversityInvite, University]:
    row = (
        await session.execute(
            select(UniversityInvite, University)
            .join(University, University.id == UniversityInvite.university_id)
            .where(UniversityInvite.slug == slug)
        )
    ).first()
    if row is None:
        raise AppError(404, "invite_not_found", "This invite link doesn't exist.")
    return row[0], row[1]


async def invite(session: AsyncSession, slug: str) -> InviteOut:
    found, university = await _invite(session, slug)
    return InviteOut(university=university_out(university), valid=_invite_valid(found, university))


async def attribute(session: AsyncSession, user: User, slug: str) -> AttributionOut:
    """Record the invite that brought this person. The first invite wins; later ones change nothing."""
    existing = await attribution(session, user)
    if existing is not None:
        return existing
    found, university = await _invite(session, slug)
    if not _invite_valid(found, university):
        raise AppError(410, "invite_expired", "This invite link has expired.")
    session.add(InviteAttribution(user_id=user.id, invite_id=found.id))
    try:
        await session.commit()
    except IntegrityError:  # a simultaneous request recorded one first
        await session.rollback()
    result = await attribution(session, user)
    if result is None:  # pragma: no cover - the row was just written or already there
        raise AppError(409, "conflict", "Try again.")
    return result


async def attribution(session: AsyncSession, user: User) -> AttributionOut | None:
    row = (
        await session.execute(
            select(InviteAttribution, University)
            .join(UniversityInvite, UniversityInvite.id == InviteAttribution.invite_id)
            .join(University, University.id == UniversityInvite.university_id)
            .where(InviteAttribution.user_id == user.id)
        )
    ).first()
    if row is None:
        return None
    return AttributionOut(university=university_out(row[1]), attributed_at=row[0].attributed_at)


# --- memberships ---------------------------------------------------------------------------------
async def _active_membership(session: AsyncSession, user_id: uuid.UUID) -> UniversityMembership | None:
    return await session.scalar(
        select(UniversityMembership).where(
            UniversityMembership.user_id == user_id, UniversityMembership.revoked_at.is_(None)
        )
    )


async def campus_scope_allowed(session: AsyncSession, user: User) -> bool:
    """Campus scope needs a membership that is current, at a university still offering Campus (ACC-06)."""
    membership = await _active_membership(session, user.id)
    if membership is None or membership.expires_at <= _now():
        return False
    university = await session.get(University, membership.university_id)
    return university is not None and university.status == UniversityStatus.ACTIVE


async def campus(session: AsyncSession, user: User) -> CampusOut:
    membership = await _active_membership(session, user.id)
    membership_out = None
    if membership is not None:
        university = await session.get(University, membership.university_id)
        if university is None:  # pragma: no cover - the RESTRICT foreign key keeps it
            raise AppError(409, "conflict", "Try again.")
        membership_out = MembershipOut(
            university=university_out(university),
            status="active" if membership.expires_at > _now() else "expired",
            verified_at=membership.verified_at,
            expires_at=membership.expires_at,
        )
    return CampusOut(membership=membership_out, invite=await attribution(session, user))


@dataclass
class CampusVerification:
    session: AsyncSession
    redis: Redis
    settings: Settings
    send_email: Callable[[OutgoingEmail], None]

    async def send_code(self, user: User, raw_email: str) -> tuple[University, int]:
        address, domain = normalise_email(raw_email)
        university = await university_for_domain(self.session, domain)
        if university is None:
            raise AppError(
                422,
                "unknown_university",
                "Heloyu doesn't know this university yet.",
                fields={"email": ["unknown_university"]},
            )
        code = f"{secrets.randbelow(1_000_000):06d}"
        ttl = self.settings.campus_code_ttl_seconds
        pending = {
            "university_id": str(university.id),
            "email_hash": _keyed(self.settings, "email", address),
            "code_hash": _keyed(self.settings, f"code:{user.id}", code),
            "attempts": 0,
        }
        await self.redis.set(_pending_key(user.id), json.dumps(pending), ex=ttl)
        self.send_email(emails.render("campus", address, user.language, code))
        return university, ttl

    async def verify(self, user: User, code: str, ip: str | None) -> CampusOut:
        key = _pending_key(user.id)
        raw = await self.redis.get(key)
        if raw is None:
            raise AppError(400, "code_expired", "This code has expired. Ask for a new one.")
        pending = json.loads(raw)
        expected = pending["code_hash"]
        if not hmac.compare_digest(expected, _keyed(self.settings, f"code:{user.id}", code)):
            pending["attempts"] += 1
            if pending["attempts"] >= self.settings.verification_max_attempts:
                await self.redis.delete(key)
                raise AppError(400, "code_expired", "Too many wrong codes. Ask for a new one.")
            await self.redis.set(key, json.dumps(pending), ex=max(int(await self.redis.ttl(key)), 1))
            raise AppError(400, "invalid_code", "That code isn't right.")
        await self.redis.delete(key)

        university_id = uuid.UUID(pending["university_id"])
        university = await self.session.get(University, university_id)
        if university is None or university.status != UniversityStatus.ACTIVE:
            raise AppError(409, "university_unavailable", "This university isn't on Heloyu right now.")

        now = _now()
        current = await _active_membership(self.session, user.id)
        if current is not None:  # verifying again renews, or moves to another university
            current.revoked_at = now
            current.revoked_reason = "replaced"
            await self.session.flush()
        membership = UniversityMembership(
            user_id=user.id,
            university_id=university_id,
            email_hash=pending["email_hash"],
            verified_at=now,
            expires_at=now + timedelta(days=self.settings.campus_membership_days),
        )
        self.session.add(membership)
        try:
            await self.session.flush()
        except IntegrityError as error:
            await self.session.rollback()
            raise AppError(
                409, "email_in_use", "This university email already belongs to another Heloyu account."
            ) from error
        record(
            self.session,
            "campus.verified",
            actor_type="user",
            actor_id=user.id,
            subject_type="university_membership",
            subject_id=membership.id,
            ip=ip,
            details={"university_id": str(university_id), "renewed": current is not None},
        )
        await self.session.commit()
        return await campus(self.session, user)


async def leave(session: AsyncSession, user: User, ip: str | None) -> None:
    """End the person's membership. Campus scope stops working; nothing is broadened silently: the
    saved scope stays Campus until the person chooses another (ACC-06)."""
    result = await session.execute(
        update(UniversityMembership)
        .where(UniversityMembership.user_id == user.id, UniversityMembership.revoked_at.is_(None))
        .values(revoked_at=_now(), revoked_reason="left")
        .returning(UniversityMembership.id)
    )
    ended = result.scalar_one_or_none()
    if ended is not None:
        record(
            session,
            "campus.left",
            actor_type="user",
            actor_id=user.id,
            subject_type="university_membership",
            subject_id=ended,
            ip=ip,
        )
    await session.commit()
