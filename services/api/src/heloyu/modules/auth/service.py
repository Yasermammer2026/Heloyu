"""Account authentication flows on top of GoTrue (ADR 0001).

Responses never reveal whether an e-mail is registered: registration and password recovery always answer
"accepted" after a minimum duration, and the e-mail tells the owner what happened.
"""

import asyncio
import hashlib
import json
import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

import jwt
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import keep_new_session, revoke_all_sessions, revoke_session
from heloyu.core.config import Settings
from heloyu.core.errors import AppError, forbidden, unauthorized
from heloyu.infrastructure import ratelimit
from heloyu.infrastructure.email import OutgoingEmail
from heloyu.infrastructure.ratelimit import Limit
from heloyu.integrations.auth_provider import (
    AuthProviderError,
    AuthProviderUnavailableError,
    GoTrueClient,
    ProviderSession,
)
from heloyu.modules.accounts import service as accounts
from heloyu.modules.accounts.models import AccountStatus, ConsentKind, User
from heloyu.modules.audit.service import record
from heloyu.modules.auth import emails
from heloyu.modules.auth.schemas import (
    ForgotPasswordIn,
    OAuthExchangeIn,
    RegisterIn,
    ResetPasswordIn,
    SessionOut,
    SignInIn,
    VerifyIn,
)
from heloyu.modules.staff.models import StaffMember

logger = logging.getLogger("heloyu.auth")

REGISTER_IP = Limit("register-ip", 20, 3600)
# The isolated emulator and all its fictional accounts share one network address.
TEST_REGISTER_IP = Limit("register-ip", 200, 3600)
REGISTER_EMAIL = Limit("register-email", 5, 3600)
VERIFY_EMAIL = Limit("verify-email", 10, 900)
SIGN_IN_ACCOUNT = Limit("sign-in-account", 10, 900)
SIGN_IN_IP = Limit("sign-in-ip", 50, 900)
REFRESH_IP = Limit("refresh-ip", 120, 60)
FORGOT_EMAIL = Limit("forgot-email", 3, 3600)
FORGOT_IP = Limit("forgot-ip", 20, 3600)
OAUTH_IP = Limit("oauth-ip", 30, 900)

UNIFORM_SECONDS = 0.6  # registration/recovery responses take at least this long, whatever the path
RECOVERY_TTL_SECONDS = 3600
TEST_ONLY_PROVIDERS = frozenset({"keycloak"})
SUPPORTED_PROVIDERS = frozenset({"google", "apple"}) | TEST_ONLY_PROVIDERS


def enabled_providers(settings: Settings) -> list[str]:
    """OAuth providers the app may offer: configured, supported, and test-only ones only under test."""
    return [
        provider
        for provider in settings.auth_oauth_providers
        if provider in SUPPORTED_PROVIDERS
        and (provider not in TEST_ONLY_PROVIDERS or settings.environment == "test")
    ]


Purpose = Literal["signup", "recovery"]


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _pending_key(purpose: Purpose, email: str) -> str:
    return f"auth:pending:{purpose}:{_digest(email.strip().lower())}"


def _unavailable(error: AuthProviderUnavailableError) -> AppError:
    logger.warning("Auth provider unavailable: %s", error)
    return AppError(503, "auth_unavailable", "Sign-in is temporarily unavailable. Try again soon.")


@dataclass
class AuthService:
    session: AsyncSession
    redis: Redis
    provider: GoTrueClient
    settings: Settings
    ip: str
    # Queues an e-mail for delivery after the response (so timing never reveals whether an address exists).
    send_email: Callable[[OutgoingEmail], None]

    # --- helpers --------------------------------------------------------------------------------
    async def _uniform(self, started: float) -> None:
        remaining = UNIFORM_SECONDS - (time.monotonic() - started)
        if remaining > 0:
            await asyncio.sleep(remaining)

    async def _save_pending(self, purpose: Purpose, email: str, data: dict[str, Any], ttl: int) -> None:
        await self.redis.set(_pending_key(purpose, email), json.dumps(data), ex=ttl)

    async def _load_pending(self, purpose: Purpose, email: str, binding: str) -> dict[str, Any]:
        raw = await self.redis.get(_pending_key(purpose, email))
        if raw is None:
            raise AppError(400, "code_expired", "This code has expired. Ask for a new one.")
        pending: dict[str, Any] = json.loads(raw)
        if pending.get("binding") != _digest(binding):
            raise forbidden("verification_device_mismatch", "Use the device where you asked for the code.")
        return pending

    async def _count_failure(
        self, purpose: Purpose, email: str, pending: dict[str, Any], cause: AuthProviderError
    ) -> AppError:
        # GoTrue's reason only (never the address or the code), so a refused code can be diagnosed.
        logger.info("Code refused by provider (%s): %s %s", purpose, cause.status, cause.code)
        pending["attempts"] = int(pending.get("attempts", 0)) + 1
        key = _pending_key(purpose, email)
        if pending["attempts"] >= self.settings.verification_max_attempts:
            await self.redis.delete(key)
            return AppError(400, "code_expired", "Too many wrong codes. Ask for a new one.")
        ttl = await self.redis.ttl(key)
        await self.redis.set(key, json.dumps(pending), ex=max(int(ttl), 1))
        return AppError(400, "invalid_code", "That code isn't right.")

    async def _session_out(self, provider_session: ProviderSession, user: User) -> SessionOut:
        claims = jwt.decode(provider_session.access_token, options={"verify_signature": False})
        await keep_new_session(self.redis, user.auth_subject, str(claims.get("session_id", "")))
        return SessionOut(
            access_token=provider_session.access_token,
            refresh_token=provider_session.refresh_token,
            expires_in=provider_session.expires_in,
            account=accounts.account_out(user, provider_session.user.email),
        )

    async def _user_for(self, provider_session: ProviderSession, language: str = "en") -> tuple[User, bool]:
        """The Heloyu account for a GoTrue user; created (awaiting eligibility) if it doesn't exist."""
        subject = uuid.UUID(provider_session.user.id)
        user = await accounts.find_by_subject(self.session, subject)
        if user is not None:
            return user, False
        if await self.session.scalar(select(StaffMember.id).where(StaffMember.auth_subject == subject)):
            # Staff accounts are for the admin only; they never become product accounts (ADR 0007).
            raise unauthorized("invalid_credentials", "Email or password is incorrect.")
        user = User(auth_subject=subject, status=AccountStatus.PENDING_ELIGIBILITY, language=language)
        self.session.add(user)
        await self.session.flush()
        return user, True

    def _refuse_status(self, user: User) -> None:
        # A restricted person may sign in: every product route still refuses them (core.auth), but they can
        # see why, appeal and contact support (SAF-03).
        if user.status == AccountStatus.DELETED:
            raise unauthorized("invalid_credentials", "Email or password is incorrect.")

    # --- registration ---------------------------------------------------------------------------
    async def register(self, data: RegisterIn) -> None:
        started = time.monotonic()
        email = data.email.lower()
        accounts.check_date_of_birth(data.date_of_birth, self.settings.minimum_age)
        await accounts.check_legal_versions(self.session, data.terms_version, data.privacy_version)
        await ratelimit.enforce(
            self.redis, TEST_REGISTER_IP if self.settings.environment == "test" else REGISTER_IP, self.ip
        )
        await ratelimit.enforce(self.redis, REGISTER_EMAIL, email)
        try:
            existing = await self.provider.find_user_by_email(email)
            if existing is not None and existing.email_confirmed:
                self.send_email(emails.render("account_exists", email, data.language))
                await self._uniform(started)
                return
            if existing is not None:
                # Unconfirmed: whoever registers last sets the password; the code goes to the inbox owner.
                await self.provider.delete_user(existing.id)
            link = await self.provider.generate_link(
                "signup", email, password=data.password, data={"language": data.language}
            )
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            if error.code == "weak_password":
                raise AppError(
                    422, "validation_failed", "Choose a stronger password.", fields={"password": ["weak"]}
                ) from error
            logger.warning("Registration refused by provider: %s", error.code)
            raise AppError(400, "registration_failed", "We couldn't create the account.") from error
        pending = {
            "binding": _digest(data.device_binding),
            "date_of_birth": data.date_of_birth.isoformat(),
            "terms_version": data.terms_version,
            "privacy_version": data.privacy_version,
            "language": data.language,
            "subject": link.user.id,
            "attempts": 0,
        }
        await self._save_pending("signup", email, pending, self.settings.verification_ttl_seconds)
        self.send_email(emails.render("verify", email, data.language, link.email_otp))
        await self._uniform(started)

    async def verify(self, data: VerifyIn) -> SessionOut:
        email = data.email.lower()
        await ratelimit.enforce(self.redis, VERIFY_EMAIL, email)
        pending = await self._load_pending("signup", email, data.device_binding)
        try:
            provider_session = await self.provider.verify_otp("signup", email, data.code)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            raise await self._count_failure("signup", email, pending, error) from error
        await self.redis.delete(_pending_key("signup", email))
        subject = uuid.UUID(provider_session.user.id)
        user = await accounts.find_by_subject(self.session, subject)
        if user is None:
            user = User(
                auth_subject=subject,
                status=AccountStatus.ONBOARDING,
                date_of_birth=date.fromisoformat(pending["date_of_birth"]),
                language=pending["language"],
            )
            self.session.add(user)
            await self.session.flush()
            accounts.grant(self.session, user.id, ConsentKind.TERMS, "registration", pending["terms_version"])
            accounts.grant(
                self.session, user.id, ConsentKind.PRIVACY, "registration", pending["privacy_version"]
            )
            record(
                self.session,
                "account.registered",
                actor_type="user",
                actor_id=user.id,
                subject_type="user",
                subject_id=user.id,
                ip=self.ip,
                details={"method": "email"},
            )
        await self.session.commit()
        return await self._session_out(provider_session, user)

    # --- sign in / sessions ---------------------------------------------------------------------
    async def sign_in(self, data: SignInIn) -> SessionOut:
        email = data.email.lower()
        await ratelimit.enforce(self.redis, SIGN_IN_IP, self.ip)
        await ratelimit.enforce(self.redis, SIGN_IN_ACCOUNT, f"{email}|{self.ip}", email)
        try:
            provider_session = await self.provider.sign_in_password(email, data.password, client_ip=self.ip)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            if error.code == "email_not_confirmed":
                raise forbidden("email_not_verified", "Confirm your email first.") from error
            if error.code == "user_banned":
                raise forbidden("account_restricted", "This account is restricted.") from error
            raise unauthorized("invalid_credentials", "Email or password is incorrect.") from error
        user, _ = await self._user_for(provider_session)
        self._refuse_status(user)
        record(
            self.session,
            "auth.signed_in",
            actor_type="user",
            actor_id=user.id,
            subject_type="user",
            subject_id=user.id,
            ip=self.ip,
            details={"method": "password"},
        )
        await self.session.commit()
        await ratelimit.reset(self.redis, SIGN_IN_ACCOUNT, f"{email}|{self.ip}")
        return await self._session_out(provider_session, user)

    async def refresh(self, refresh_token: str) -> SessionOut:
        await ratelimit.enforce(self.redis, REFRESH_IP, self.ip)
        try:
            provider_session = await self.provider.refresh(refresh_token)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            if error.code == "user_banned":
                raise forbidden("account_restricted", "This account is restricted.") from error
            raise unauthorized("session_revoked", "This session has ended. Sign in again.") from error
        user = await accounts.find_by_subject(self.session, uuid.UUID(provider_session.user.id))
        if user is None:
            raise unauthorized("session_revoked", "This session has ended. Sign in again.")
        self._refuse_status(user)
        return await self._session_out(provider_session, user)

    async def sign_out(self, user: User, access_token: str, session_id: str, everywhere: bool) -> None:
        try:
            await self.provider.logout(access_token, "global" if everywhere else "local")
        except AuthProviderError:
            pass  # already signed out at the provider; still revoke locally
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        if everywhere:
            await revoke_all_sessions(self.redis, user.auth_subject, self.settings)
        else:
            await revoke_session(self.redis, session_id, self.settings)
        record(
            self.session,
            "auth.signed_out",
            actor_type="user",
            actor_id=user.id,
            subject_type="user",
            subject_id=user.id,
            ip=self.ip,
            details={"everywhere": everywhere},
        )
        await self.session.commit()

    # --- password recovery ----------------------------------------------------------------------
    async def forgot_password(self, data: ForgotPasswordIn) -> None:
        started = time.monotonic()
        email = data.email.lower()
        await ratelimit.enforce(self.redis, FORGOT_IP, self.ip)
        await ratelimit.enforce(self.redis, FORGOT_EMAIL, email)
        try:
            existing = await self.provider.find_user_by_email(email)
            if existing is None or not existing.email_confirmed:
                await self._uniform(started)
                return
            link = await self.provider.generate_link("recovery", email)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError:
            await self._uniform(started)
            return
        await self._save_pending(
            "recovery", email, {"binding": _digest(data.device_binding), "attempts": 0}, RECOVERY_TTL_SECONDS
        )
        user = await accounts.find_by_subject(self.session, uuid.UUID(existing.id))
        language = user.language if user else data.language
        self.send_email(emails.render("recovery", email, language, link.email_otp))
        await self._uniform(started)

    async def reset_password(self, data: ResetPasswordIn) -> SessionOut:
        email = data.email.lower()
        await ratelimit.enforce(self.redis, VERIFY_EMAIL, email)
        pending = await self._load_pending("recovery", email, data.device_binding)
        try:
            recovery = await self.provider.verify_otp("recovery", email, data.code)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            raise await self._count_failure("recovery", email, pending, error) from error
        await self.redis.delete(_pending_key("recovery", email))
        try:
            await self.provider.update_password(recovery.access_token, data.new_password)
            await self.provider.logout(recovery.access_token, "global")
            await revoke_all_sessions(self.redis, uuid.UUID(recovery.user.id), self.settings)
            provider_session = await self.provider.sign_in_password(
                email, data.new_password, client_ip=self.ip
            )
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            if error.code in {"weak_password", "same_password"}:
                raise AppError(
                    422,
                    "validation_failed",
                    "Choose a different password.",
                    fields={"new_password": [error.code]},
                ) from error
            if error.code == "user_banned":
                raise forbidden("account_restricted", "This account is restricted.") from error
            raise AppError(400, "reset_failed", "We couldn't reset the password.") from error
        user, _ = await self._user_for(provider_session)
        self._refuse_status(user)
        record(
            self.session,
            "auth.password_reset",
            actor_type="user",
            actor_id=user.id,
            subject_type="user",
            subject_id=user.id,
            ip=self.ip,
        )
        await self.session.commit()
        return await self._session_out(provider_session, user)

    # --- external providers ---------------------------------------------------------------------
    def oauth_authorize_url(self, provider: str, code_challenge: str) -> str:
        if provider not in enabled_providers(self.settings):
            raise AppError(404, "provider_unavailable", "This sign-in option isn't available.")
        return self.provider.authorize_url(provider, code_challenge)

    async def oauth_exchange(self, data: OAuthExchangeIn) -> SessionOut:
        await ratelimit.enforce(self.redis, OAUTH_IP, self.ip)
        try:
            provider_session = await self.provider.exchange_code(data.auth_code, data.code_verifier)
        except AuthProviderUnavailableError as error:
            raise _unavailable(error) from error
        except AuthProviderError as error:
            if error.code == "user_banned":
                raise forbidden("account_restricted", "This account is restricted.") from error
            raise AppError(400, "oauth_failed", "Sign-in didn't complete. Try again.") from error
        user, created = await self._user_for(provider_session, data.language)
        self._refuse_status(user)
        record(
            self.session,
            "account.created" if created else "auth.signed_in",
            actor_type="user",
            actor_id=user.id,
            subject_type="user",
            subject_id=user.id,
            ip=self.ip,
            details={"method": "oauth", "providers": list(provider_session.user.providers)},
        )
        await self.session.commit()
        return await self._session_out(provider_session, user)
