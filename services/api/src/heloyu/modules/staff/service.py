"""Staff sign-in (password, then TOTP to aal2), password codes, and staff management (ADM-01).

Staff accounts are Supabase Auth users of their own: an address that already has a product account can't
become staff, and product sign-in refuses staff accounts. Nobody ever sees or stores a staff password: a new
member gets a one-time code by e-mail and chooses their own. See docs/decisions/0007-staff-administration.md.
"""

import contextlib
import logging
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass

import jwt
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import keep_new_session, revoke_all_sessions, revoke_session
from heloyu.core.config import Settings
from heloyu.core.errors import AppError, conflict, invalid, not_found, unauthorized
from heloyu.infrastructure import ratelimit
from heloyu.infrastructure.email import OutgoingEmail
from heloyu.infrastructure.models import utcnow
from heloyu.infrastructure.ratelimit import Limit
from heloyu.integrations.auth_provider.gotrue import (
    AuthProviderError,
    AuthProviderUnavailableError,
    GoTrueClient,
    ProviderSession,
)
from heloyu.modules.audit.service import record
from heloyu.modules.auth import emails
from heloyu.modules.staff.dependencies import StaffPrincipal
from heloyu.modules.staff.models import StaffMember, StaffRole
from heloyu.modules.staff.permissions import permissions_for
from heloyu.modules.staff.schemas import (
    StaffCreateIn,
    StaffMeOut,
    StaffOut,
    StaffPasswordForgotIn,
    StaffPasswordSetIn,
    StaffSignInIn,
    StaffSignInOut,
    StaffTokensOut,
    StaffUpdateIn,
    TotpEnrolmentOut,
    TotpVerifyIn,
)

logger = logging.getLogger(__name__)

SIGN_IN_ACCOUNT = Limit("staff-sign-in-account", 5, 900)
SIGN_IN_IP = Limit("staff-sign-in-ip", 30, 900)
TOTP = Limit("staff-totp", 5, 900)
PASSWORD_CODE = Limit("staff-password-code", 5, 3600)  # per staff address
# Per client address: every admin request comes from the admin server, so a whole team shares this one.
PASSWORD_CODE_IP = Limit("staff-password-code-ip", 30, 3600)
REFRESH = Limit("staff-refresh", 120, 900)
TOTP_REPLAY_SECONDS = 120  # a TOTP code is valid for ~90 s around its step; each one is accepted once

Mailer = Callable[[OutgoingEmail], None]


def _unavailable(error: AuthProviderUnavailableError) -> AppError:
    logger.warning("Auth provider unavailable (staff): %s", error)
    return AppError(503, "auth_unavailable", "Sign-in is temporarily unavailable. Try again soon.")


def _bad_credentials() -> AppError:
    return unauthorized("invalid_credentials", "Email or password is incorrect.")


def _bad_code() -> AppError:
    return AppError(400, "invalid_code", "That code isn't right or has expired.")


def _tokens(provider_session: ProviderSession) -> StaffTokensOut:
    return StaffTokensOut(
        access_token=provider_session.access_token,
        refresh_token=provider_session.refresh_token,
        expires_in=provider_session.expires_in,
    )


def _claims(access_token: str) -> dict[str, object]:
    claims: dict[str, object] = jwt.decode(access_token, options={"verify_signature": False})
    return claims


def staff_out(member: StaffMember) -> StaffOut:
    return StaffOut(
        id=member.id,
        email=member.email,
        display_name=member.display_name,
        role=StaffRole(member.role),
        active=member.active,
        created_at=member.created_at,
    )


def me_out(member: StaffMember) -> StaffMeOut:
    return StaffMeOut(**staff_out(member).model_dump(), permissions=sorted(permissions_for(member.role)))


async def find_by_subject(session: AsyncSession, subject: uuid.UUID) -> StaffMember | None:
    return await session.scalar(select(StaffMember).where(StaffMember.auth_subject == subject))


async def _by_email(session: AsyncSession, email: str) -> StaffMember | None:
    return await session.scalar(select(StaffMember).where(StaffMember.email == email.strip().lower()))


@dataclass
class StaffAuth:
    session: AsyncSession
    redis: Redis
    provider: GoTrueClient
    settings: Settings
    ip: str
    send_email: Mailer

    async def sign_in(self, data: StaffSignInIn) -> StaffSignInOut:
        email = data.email.lower()
        await ratelimit.enforce(self.redis, SIGN_IN_IP, self.ip)
        await ratelimit.enforce(self.redis, SIGN_IN_ACCOUNT, f"{email}|{self.ip}", email)
        try:
            provider_session = await self.provider.sign_in_password(email, data.password, client_ip=self.ip)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            raise _bad_credentials() from error
        member = await find_by_subject(self.session, uuid.UUID(provider_session.user.id))
        if member is None or not member.active:
            # A product account, or a disabled member: the same answer as a wrong password.
            with contextlib.suppress(AuthProviderError, AuthProviderUnavailableError):
                await self.provider.logout(provider_session.access_token)
            raise _bad_credentials()
        try:
            factors = await self.provider.factors(provider_session.access_token)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        verified = [f for f in factors if f.factor_type == "totp" and f.status == "verified"]
        # A session started here stays valid right after a revoke-all (a new password) in the same second.
        session_id = str(_claims(provider_session.access_token).get("session_id", ""))
        await keep_new_session(self.redis, member.auth_subject, session_id)
        await ratelimit.reset(self.redis, SIGN_IN_ACCOUNT, f"{email}|{self.ip}")
        record(
            self.session,
            "staff.password_accepted",
            actor_type="staff",
            actor_id=member.id,
            subject_type="staff",
            subject_id=member.id,
            ip=self.ip,
        )
        await self.session.commit()
        return StaffSignInOut(
            **_tokens(provider_session).model_dump(),
            mfa="verify" if verified else "enrol",
            factor_id=verified[0].id if verified else None,
        )

    async def enrol(self, principal: StaffPrincipal) -> TotpEnrolmentOut:
        try:
            factors = await self.provider.factors(principal.access_token)
            if any(f.status == "verified" for f in factors):
                raise conflict("mfa_already_enrolled", "An authenticator is already set up.")
            for factor in factors:  # an earlier, unfinished set-up
                await self.provider.unenroll(principal.access_token, factor.id)
            enrolment = await self.provider.enroll_totp(principal.access_token, "Heloyu admin", "Heloyu")
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            logger.warning("TOTP enrolment refused: %s %s", error.status, error.code)
            raise AppError(400, "mfa_enrolment_failed", "Setting up the authenticator failed.") from error
        record(
            self.session,
            "staff.mfa_enrolment_started",
            actor_type="staff",
            actor_id=principal.member.id,
            subject_type="staff",
            subject_id=principal.member.id,
            ip=self.ip,
        )
        await self.session.commit()
        return TotpEnrolmentOut(
            factor_id=enrolment.factor_id,
            secret=enrolment.secret,
            uri=enrolment.uri,
            qr_code=enrolment.qr_code,
        )

    async def verify(self, principal: StaffPrincipal, data: TotpVerifyIn) -> StaffTokensOut:
        member = principal.member
        await ratelimit.enforce(self.redis, TOTP, str(member.id))
        # GoTrue accepts the same code again inside its window (ADR 0001): accept each code once.
        fresh = await self.redis.set(
            f"staff-totp-used:{member.id}:{data.code}", "1", nx=True, ex=TOTP_REPLAY_SECONDS
        )
        if not fresh:
            raise _bad_code()
        try:
            provider_session = await self.provider.verify_totp(
                principal.access_token, data.factor_id, data.code
            )
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            raise _bad_code() from error
        claims = _claims(provider_session.access_token)
        if claims.get("aal") != "aal2":  # pragma: no cover - GoTrue always raises the level on success
            raise _bad_code()
        await keep_new_session(self.redis, member.auth_subject, str(claims.get("session_id", "")))
        await ratelimit.reset(self.redis, TOTP, str(member.id))
        record(
            self.session,
            "staff.signed_in",
            actor_type="staff",
            actor_id=member.id,
            subject_type="staff",
            subject_id=member.id,
            ip=self.ip,
            details={"method": "password+totp"},
        )
        await self.session.commit()
        return _tokens(provider_session)

    async def refresh(self, refresh_token: str) -> StaffTokensOut:
        await ratelimit.enforce(self.redis, REFRESH, self.ip)
        try:
            provider_session = await self.provider.refresh(refresh_token)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            raise unauthorized("session_revoked", "This session has ended. Sign in again.") from error
        member = await find_by_subject(self.session, uuid.UUID(provider_session.user.id))
        if member is None or not member.active:
            raise unauthorized("session_revoked", "This session has ended. Sign in again.")
        return _tokens(provider_session)

    async def sign_out(self, principal: StaffPrincipal) -> None:
        with contextlib.suppress(AuthProviderError, AuthProviderUnavailableError):
            await self.provider.logout(principal.access_token)
        await revoke_session(self.redis, principal.claims.session_id, self.settings)
        record(
            self.session,
            "staff.signed_out",
            actor_type="staff",
            actor_id=principal.member.id,
            subject_type="staff",
            subject_id=principal.member.id,
            ip=self.ip,
        )
        await self.session.commit()

    async def forgot_password(self, data: StaffPasswordForgotIn) -> None:
        """Always accepted; only an active member's address gets a code."""
        email = data.email.lower()
        await ratelimit.enforce(self.redis, PASSWORD_CODE_IP, self.ip)
        await ratelimit.enforce(self.redis, PASSWORD_CODE, email)
        member = await _by_email(self.session, email)
        if member is None or not member.active:
            return
        try:
            link = await self.provider.generate_link("recovery", email)
        except (AuthProviderError, AuthProviderUnavailableError) as error:
            logger.warning("Staff password code not sent: %s", error)
            return
        self.send_email(emails.render("staff_recovery", email, data.language, link.email_otp))

    async def set_password(self, data: StaffPasswordSetIn) -> None:
        email = data.email.lower()
        await ratelimit.enforce(self.redis, PASSWORD_CODE_IP, f"set|{self.ip}")
        await ratelimit.enforce(self.redis, PASSWORD_CODE, f"set|{email}")
        member = await _by_email(self.session, email)
        if member is None or not member.active:
            raise _bad_code()
        try:
            provider_session = await self.provider.verify_otp("recovery", email, data.code)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            raise _bad_code() from error
        try:
            await self.provider.update_password(provider_session.access_token, data.password)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            raise invalid({"password": [error.code]}, "Choose a different password.") from error
        with contextlib.suppress(AuthProviderError, AuthProviderUnavailableError):
            await self.provider.logout(provider_session.access_token, scope="global")
        await revoke_all_sessions(self.redis, member.auth_subject, self.settings)
        record(
            self.session,
            "staff.password_set",
            actor_type="staff",
            actor_id=member.id,
            subject_type="staff",
            subject_id=member.id,
            ip=self.ip,
        )
        await self.session.commit()


# --- management (administrators; the first one through the CLI) -------------------------------------
async def list_staff(session: AsyncSession) -> list[StaffOut]:
    members = await session.scalars(select(StaffMember).order_by(StaffMember.created_at))
    return [staff_out(member) for member in members]


async def create_staff(
    session: AsyncSession,
    provider: GoTrueClient,
    send_email: Mailer,
    data: StaffCreateIn,
    *,
    actor: StaffMember | None,
) -> StaffOut:
    email = data.email.lower()
    if await _by_email(session, email) is not None:
        raise conflict("staff_exists", "This address already has a staff account.")
    try:
        if await provider.find_user_by_email(email) is not None:
            raise conflict(
                "email_in_use", "This address has a Heloyu account. Staff need a separate work address."
            )
        # A random password nobody learns: the member chooses their own with the e-mailed code.
        user = await provider.create_user(email, secrets.token_urlsafe(48), email_confirm=True)
        link = await provider.generate_link("recovery", email)
    except AuthProviderUnavailableError as error:
        raise _unavailable(error) from error
    except AuthProviderError as error:
        logger.warning("Staff account not created: %s %s", error.status, error.code)
        raise conflict("email_in_use", "This address can't be used for a staff account.") from error
    member = StaffMember(
        auth_subject=uuid.UUID(user.id),
        email=email,
        display_name=data.display_name.strip(),
        role=data.role,
        created_by=actor.id if actor else None,
    )
    session.add(member)
    await session.flush()
    record(
        session,
        "staff.created",
        actor_type="staff" if actor else "system",
        actor_id=actor.id if actor else None,
        subject_type="staff",
        subject_id=member.id,
        details={"role": data.role.value},
    )
    await session.commit()
    send_email(emails.render("staff_invite", email, data.language, link.email_otp))
    return staff_out(member)


async def _member(session: AsyncSession, member_id: uuid.UUID) -> StaffMember:
    member = await session.get(StaffMember, member_id)
    if member is None:
        raise not_found("staff member")
    return member


async def update_staff(
    session: AsyncSession,
    provider: GoTrueClient,
    redis: Redis,
    settings: Settings,
    member_id: uuid.UUID,
    data: StaffUpdateIn,
    *,
    actor: StaffMember,
) -> StaffOut:
    member = await _member(session, member_id)
    if member.id == actor.id:
        raise conflict("cannot_change_self", "Ask another administrator to change your own account.")
    # The actor is an active administrator other than this member, so a change here never leaves Heloyu
    # without one.
    changes: dict[str, str | bool] = {}
    if data.role is not None and data.role != member.role:
        changes["role"] = data.role.value
        member.role = data.role
    if data.active is not None and data.active != member.active:
        changes["active"] = data.active
        member.active = data.active
        member.disabled_at = None if data.active else utcnow()
        try:
            await provider.set_banned(str(member.auth_subject), not data.active)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
    if changes:
        # A new role or a disabled account applies from the next request: end current sessions.
        await revoke_all_sessions(redis, member.auth_subject, settings)
        record(
            session,
            "staff.updated",
            actor_type="staff",
            actor_id=actor.id,
            subject_type="staff",
            subject_id=member.id,
            details=changes,
        )
        await session.commit()
    return staff_out(member)


async def reset_mfa(
    session: AsyncSession,
    provider: GoTrueClient,
    redis: Redis,
    settings: Settings,
    member_id: uuid.UUID,
    *,
    actor: StaffMember,
) -> None:
    member = await _member(session, member_id)
    if member.id == actor.id:
        raise conflict("cannot_change_self", "Ask another administrator to change your own account.")
    try:
        removed = await provider.admin_delete_factors(str(member.auth_subject))
    except AuthProviderUnavailableError as error:
        raise _unavailable(error) from error
    await revoke_all_sessions(redis, member.auth_subject, settings)
    record(
        session,
        "staff.mfa_reset",
        actor_type="staff",
        actor_id=actor.id,
        subject_type="staff",
        subject_id=member.id,
        details={"factors_removed": removed},
    )
    await session.commit()
