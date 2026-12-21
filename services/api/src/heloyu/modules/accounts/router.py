import contextlib
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import AnyAccount, RestrictableAccount, revoke_all_sessions
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import ErrorResponse, forbidden
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.integrations.auth_provider import AuthProviderError, GoTrueClient, get_auth_provider
from heloyu.modules.accounts import service as accounts
from heloyu.modules.accounts.eligibility import date_of_birth_problem
from heloyu.modules.accounts.models import AccountStatus, ConsentKind, LegalKind
from heloyu.modules.accounts.schemas import (
    AccountOut,
    AccountUpdate,
    EligibilityIn,
    Language,
    LegalDocumentOut,
)
from heloyu.modules.audit.service import record
from heloyu.modules.safety import service as safety

router = APIRouter(
    tags=["account"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422)}
)

Session = Annotated[AsyncSession, Depends(get_session)]


@router.get("/v1/me")
async def me(principal: RestrictableAccount, session: Session) -> AccountOut:
    """Restricted accounts can read this too, so the app can explain the restriction."""
    if principal.user.status == AccountStatus.RESTRICTED:
        await safety.expire_if_due(session, principal.user)  # a restriction past its end is lifted now
        await session.commit()
    return accounts.account_out(principal.user, principal.claims.email)


@router.patch("/v1/me")
async def update_me(data: AccountUpdate, principal: AnyAccount, session: Session) -> AccountOut:
    principal.user.language = data.language
    await session.commit()
    return accounts.account_out(principal.user, principal.claims.email)


@router.post("/v1/me/eligibility")
async def confirm_eligibility(
    data: EligibilityIn,
    principal: AnyAccount,
    session: Session,
    redis: Annotated[Redis, Depends(get_redis)],
    provider: Annotated[GoTrueClient, Depends(get_auth_provider)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AccountOut:
    """For accounts created through Google/Apple: date of birth and consent before anything else.

    Under the minimum age the account is removed straight away and the date of birth is not kept.
    """
    user = principal.user
    if user.status != AccountStatus.PENDING_ELIGIBILITY:
        raise forbidden("already_eligible", "Eligibility is already confirmed.")
    problem = date_of_birth_problem(data.date_of_birth, accounts.today_utc(), settings.minimum_age)
    if problem == "under_minimum_age":
        await revoke_all_sessions(redis, user.auth_subject, settings)
        with contextlib.suppress(AuthProviderError):
            await provider.delete_user(str(user.auth_subject))
        record(
            session,
            "account.ineligible_removed",
            actor_type="system",
            subject_type="user",
            subject_id=user.id,
        )
        await session.delete(user)
        await session.commit()
        raise forbidden("not_eligible", "Heloyu is for adults (18+).")
    accounts.check_date_of_birth(data.date_of_birth, settings.minimum_age)
    await accounts.check_legal_versions(session, data.terms_version, data.privacy_version)
    user.date_of_birth = data.date_of_birth
    user.status = AccountStatus.ONBOARDING
    accounts.grant(session, user.id, ConsentKind.TERMS, "registration", data.terms_version)
    accounts.grant(session, user.id, ConsentKind.PRIVACY, "registration", data.privacy_version)
    record(
        session,
        "account.eligibility_confirmed",
        actor_type="user",
        actor_id=user.id,
        subject_type="user",
        subject_id=user.id,
    )
    await session.commit()
    return accounts.account_out(user, principal.claims.email)


@router.get("/v1/legal/{kind}")
async def legal_document(
    kind: Annotated[LegalKind, Path()],
    session: Session,
    locale: Annotated[Language, Query()] = "en",
) -> LegalDocumentOut:
    """The current version of a legal text (Phase 3: drafts pending legal review)."""
    document = await accounts.current_legal(session, kind, locale)
    return LegalDocumentOut.model_validate(document, from_attributes=True)
