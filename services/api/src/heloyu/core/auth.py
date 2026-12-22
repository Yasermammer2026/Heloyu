"""Access-token verification and the authenticated-principal dependency (ADR 0001).

Tokens are GoTrue ES256 JWTs verified against GoTrue's JWKS. Only ES256 is accepted, with the configured
issuer and audience. A token is also refused if its session was signed out (Redis denylist by session id)
or if the account revoked all sessions issued before a moment (sign out everywhere, password change,
restriction, deletion).
"""

import asyncio
import time
import uuid
from dataclasses import dataclass
from typing import Annotated, Any

import jwt
from fastapi import Depends, Request
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import AppError, forbidden, unauthorized
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.integrations.auth_provider import AuthProviderUnavailableError, GoTrueClient, get_auth_provider
from heloyu.modules.accounts.models import AccountStatus, User

JWKS_TTL_SECONDS = 600
JWKS_MIN_REFRESH_SECONDS = 30
PRIVILEGED_ROLES = frozenset({"service_role", "supabase_admin", "anon"})


@dataclass(frozen=True)
class TokenClaims:
    subject: uuid.UUID
    session_id: str
    issued_at: int
    expires_at: int
    aal: str
    email: str | None


class JwksCache:
    def __init__(self) -> None:
        self._keys: dict[str, jwt.PyJWK] = {}
        self._fetched_at = 0.0
        self._lock = asyncio.Lock()

    def clear(self) -> None:
        self._keys = {}
        self._fetched_at = 0.0

    async def key(self, kid: str, provider: GoTrueClient) -> jwt.PyJWK | None:
        now = time.monotonic()
        stale = now - self._fetched_at > JWKS_TTL_SECONDS
        missing = kid not in self._keys and now - self._fetched_at > JWKS_MIN_REFRESH_SECONDS
        if stale or missing:
            async with self._lock:
                if time.monotonic() - self._fetched_at > JWKS_MIN_REFRESH_SECONDS or not self._keys:
                    document = await provider.jwks()
                    self._keys = {
                        str(k["kid"]): jwt.PyJWK(k)
                        for k in document.get("keys", [])
                        if k.get("kid") and k.get("alg") == "ES256"
                    }
                    self._fetched_at = time.monotonic()
        return self._keys.get(kid)


jwks_cache = JwksCache()


async def verify_access_token(token: str, settings: Settings, provider: GoTrueClient) -> TokenClaims:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as error:
        raise unauthorized("invalid_token", "The access token is not valid.") from error
    if header.get("alg") != "ES256" or not isinstance(header.get("kid"), str):
        raise unauthorized("invalid_token", "The access token is not valid.")
    try:
        key = await jwks_cache.key(header["kid"], provider)
    except AuthProviderUnavailableError as error:
        raise AppError(503, "auth_unavailable", "Sign-in is temporarily unavailable.") from error
    if key is None:
        raise unauthorized("invalid_token", "The access token is not valid.")
    try:
        claims: dict[str, Any] = jwt.decode(
            token,
            key,
            algorithms=["ES256"],
            audience=settings.auth_jwt_audience,
            issuer=settings.auth_jwt_issuer,
            options={"require": ["exp", "iat", "sub", "session_id"]},
            leeway=5,
        )
    except jwt.ExpiredSignatureError as error:
        raise unauthorized("token_expired", "The access token has expired.") from error
    except jwt.PyJWTError as error:
        raise unauthorized("invalid_token", "The access token is not valid.") from error
    # GoTrue leaves `role` empty for ordinary users; anything privileged is never a user session.
    if claims.get("role") in PRIVILEGED_ROLES or claims.get("is_anonymous") is True:
        raise unauthorized("invalid_token", "The access token is not valid.")
    try:
        subject = uuid.UUID(str(claims["sub"]))
    except ValueError as error:
        raise unauthorized("invalid_token", "The access token is not valid.") from error
    return TokenClaims(
        subject=subject,
        session_id=str(claims["session_id"]),
        issued_at=int(claims["iat"]),
        expires_at=int(claims["exp"]),
        aal=str(claims.get("aal", "aal1")),
        email=claims.get("email"),
    )


# --- revocation -----------------------------------------------------------------------------------
def _session_key(session_id: str) -> str:
    return f"auth:revoked-session:{session_id}"


def _before_key(subject: uuid.UUID) -> str:
    return f"auth:revoked-before:{subject}"


def _exempt_key(subject: uuid.UUID) -> str:
    return f"auth:revoked-before-exempt:{subject}"


async def revoke_session(redis: Redis, session_id: str, settings: Settings) -> None:
    await redis.set(_session_key(session_id), "1", ex=settings.auth_access_token_ttl_seconds + 60)


async def revoke_all_sessions(redis: Redis, subject: uuid.UUID, settings: Settings) -> None:
    """Every access token for this account issued up to now stops working immediately. The cut-off includes a
    small margin for an auth server clock running ahead of ours; sessions started through the API after this
    call are exempted by `keep_new_session`, so the margin never locks out a fresh sign-in."""
    ttl = settings.auth_access_token_ttl_seconds + settings.auth_revocation_skew_seconds + 60
    before = int(time.time()) + settings.auth_revocation_skew_seconds
    async with redis.pipeline(transaction=True) as pipe:
        pipe.set(_before_key(subject), str(before), ex=ttl)
        pipe.delete(_exempt_key(subject))
        await pipe.execute()


async def keep_new_session(redis: Redis, subject: uuid.UUID, session_id: str) -> None:
    """A session started through the API after a revoke-all is valid even if the auth server's clock is a
    little behind ours (its `iat` could fall before the revocation instant)."""
    before_ttl = await redis.ttl(_before_key(subject))
    if before_ttl > 0:
        async with redis.pipeline(transaction=True) as pipe:
            pipe.sadd(_exempt_key(subject), session_id)
            pipe.expire(_exempt_key(subject), before_ttl)
            await pipe.execute()


async def is_revoked(redis: Redis, claims: TokenClaims) -> bool:
    async with redis.pipeline(transaction=False) as pipe:
        pipe.exists(_session_key(claims.session_id))
        pipe.get(_before_key(claims.subject))
        pipe.sismember(_exempt_key(claims.subject), claims.session_id)
        session_revoked, before, exempt = await pipe.execute()
    if session_revoked:
        return True
    return before is not None and claims.issued_at <= int(before) and not exempt


# --- dependencies ---------------------------------------------------------------------------------
@dataclass(frozen=True)
class Principal:
    user: User
    claims: TokenClaims
    access_token: str


def _bearer(request: Request) -> str:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise unauthorized("unauthenticated", "Sign in to continue.")
    return token.strip()


async def authenticated_claims(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    provider: Annotated[GoTrueClient, Depends(get_auth_provider)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> tuple[TokenClaims, str]:
    token = _bearer(request)
    claims = await verify_access_token(token, settings, provider)
    if await is_revoked(redis, claims):
        raise unauthorized("session_revoked", "This session has ended. Sign in again.")
    return claims, token


async def restrictable_account(
    authenticated: Annotated[tuple[TokenClaims, str], Depends(authenticated_claims)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Principal:
    """Signed in, any status but deleted, restricted included. Only for the few routes a restricted person
    keeps: their account, sign-out, the restriction itself, its appeal and support."""
    claims, token = authenticated
    user = await session.scalar(select(User).where(User.auth_subject == claims.subject))
    if user is None or user.status == AccountStatus.DELETED:
        raise unauthorized("account_not_found", "Sign in again.")
    return Principal(user=user, claims=claims, access_token=token)


async def _principal(principal: Annotated[Principal, Depends(restrictable_account)]) -> Principal:
    if principal.user.status == AccountStatus.RESTRICTED:
        raise forbidden("account_restricted", "This account is restricted.")
    return principal


async def any_account(principal: Annotated[Principal, Depends(_principal)]) -> Principal:
    """Signed in, whatever the account status (except restricted or deleted)."""
    return principal


async def eligible_account(principal: Annotated[Principal, Depends(_principal)]) -> Principal:
    """Signed in and past the eligibility gate (onboarding, active or in deletion grace)."""
    if principal.user.status == AccountStatus.PENDING_ELIGIBILITY:
        raise forbidden("eligibility_required", "Confirm your date of birth first.")
    return principal


async def active_account(principal: Annotated[Principal, Depends(_principal)]) -> Principal:
    if principal.user.status != AccountStatus.ACTIVE:
        code = {
            AccountStatus.PENDING_ELIGIBILITY: "eligibility_required",
            AccountStatus.ONBOARDING: "onboarding_required",
            AccountStatus.DELETION_PENDING: "deletion_pending",
        }.get(AccountStatus(principal.user.status), "account_inactive")
        raise forbidden(code, "This account cannot do this yet.")
    return principal


RestrictableAccount = Annotated[Principal, Depends(restrictable_account)]
AnyAccount = Annotated[Principal, Depends(any_account)]
EligibleAccount = Annotated[Principal, Depends(eligible_account)]
ActiveAccount = Annotated[Principal, Depends(active_account)]


def client_ip(request: Request, settings: Settings) -> str:
    if settings.trust_forwarded_for:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
