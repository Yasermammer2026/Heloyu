from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import EligibleAccount, client_ip
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.modules.accounts import service as accounts
from heloyu.modules.accounts.schemas import AccountOut
from heloyu.modules.languages.router import CATALOGUE_READS
from heloyu.modules.languages.schemas import Locale
from heloyu.modules.profiles import me
from heloyu.modules.profiles import service as profiles
from heloyu.modules.profiles.countries import countries
from heloyu.modules.profiles.page import OwnerPage, PageChange, change
from heloyu.modules.profiles.schemas import (
    AgreementIn,
    CountryOut,
    InterestOut,
    LanguagesIn,
    MyProfileOut,
    OnboardingOut,
    PreferencesIn,
    PreviewOut,
    ProfileIn,
    SettingsIn,
    SettingsOut,
    VisibilityIn,
)

router = APIRouter(
    tags=["profile"], responses={code: {"model": ErrorResponse} for code in (401, 403, 409, 422, 429)}
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
LocaleQuery = Annotated[Locale, Query(description="Language for the names shown.")]
PROFILE_WRITES = Limit("profile_write", 120, 3600)


async def _limit_writes(principal: EligibleAccount, redis: RedisClient) -> None:
    await enforce(redis, PROFILE_WRITES, str(principal.user.id))


Writes = Depends(_limit_writes)


@router.get("/v1/me/onboarding")
async def get_onboarding(principal: EligibleAccount, session: Session) -> OnboardingOut:
    """Everything saved so far and the first step still to answer (to resume after leaving)."""
    return await profiles.onboarding(session, principal.user, principal.user.language)


@router.put("/v1/me/languages", dependencies=[Writes])
async def put_languages(data: LanguagesIn, principal: EligibleAccount, session: Session) -> OnboardingOut:
    """Learning languages with levels (one active) and languages spoken (V3 p. 4)."""
    await profiles.set_languages(session, principal.user, data)
    await session.commit()
    return await profiles.onboarding(session, principal.user, principal.user.language)


@router.put("/v1/me/profile", dependencies=[Writes])
async def put_profile(data: ProfileIn, principal: EligibleAccount, session: Session) -> OnboardingOut:
    """Name and the optional answers about yourself (V3 p. 5). Empty optional answers are cleared."""
    await profiles.set_profile(session, principal.user, data)
    await session.commit()
    return await profiles.onboarding(session, principal.user, principal.user.language)


@router.put("/v1/me/preferences", dependencies=[Writes])
async def put_preferences(data: PreferencesIn, principal: EligibleAccount, session: Session) -> OnboardingOut:
    """Interests, ways and formats of practice, comfort, free times and scope (V3 p. 6)."""
    await profiles.set_preferences(session, principal.user, data)
    await session.commit()
    return await profiles.onboarding(session, principal.user, principal.user.language)


@router.post("/v1/me/onboarding/agree", dependencies=[Writes])
async def agree_onboarding(data: AgreementIn, principal: EligibleAccount, session: Session) -> OnboardingOut:
    await profiles.agree(session, principal.user, data)
    result = await profiles.onboarding(session, principal.user, principal.user.language)
    await session.commit()
    return result


@router.post("/v1/me/onboarding/complete", dependencies=[Writes])
async def complete_onboarding(principal: EligibleAccount, session: Session) -> AccountOut:
    """Activate after agreement and all questions."""
    from heloyu.modules.enrichment import jobs, service

    await profiles.complete(session, principal.user)
    wanted = await service.refresh(session, principal.user)
    await session.commit()
    if wanted:
        jobs.enqueue(principal.user.id)
    return accounts.account_out(principal.user, principal.claims.email)


@router.get("/v1/interests")
async def list_interests(
    request: Request,
    session: Session,
    redis: RedisClient,
    settings: Annotated[Settings, Depends(get_settings)],
    locale: LocaleQuery = "en",
) -> list[InterestOut]:
    await enforce(redis, CATALOGUE_READS, client_ip(request, settings))
    return await profiles.interests(session, locale)


@router.get("/v1/countries")
async def list_countries(
    request: Request,
    redis: RedisClient,
    settings: Annotated[Settings, Depends(get_settings)],
    locale: LocaleQuery = "en",
) -> list[CountryOut]:
    """Countries (ISO 3166-1, names from CLDR) for the self-declared home country."""
    await enforce(redis, CATALOGUE_READS, client_ip(request, settings))
    return [CountryOut(code=code, name=name) for code, name in countries(locale)]


# --- after onboarding: own profile, visibility and settings (V3 p. 27) -------------------------------
@router.get("/v1/me/profile")
async def my_profile(principal: EligibleAccount, session: Session) -> MyProfileOut:
    """Every profile line with who sees it. Only the owner ever receives Hidden lines."""
    return await me.my_profile(session, principal.user, principal.user.language)


@router.put("/v1/me/visibility/{field}", dependencies=[Writes], responses={404: {"model": ErrorResponse}})
async def set_visibility(
    field: Annotated[str, Path(min_length=2, max_length=24, description="The profile line.")],
    data: VisibilityIn,
    principal: EligibleAccount,
    session: Session,
) -> MyProfileOut:
    """Choose who sees one line: Hidden, Matches or Close."""
    await me.set_visibility(session, principal.user, field, data.visibility)
    await session.commit()
    return await me.my_profile(session, principal.user, principal.user.language)


@router.get("/v1/me/profile/preview")
async def preview_profile(
    principal: EligibleAccount,
    session: Session,
    viewer: Annotated[
        Literal["match", "close"], Query(alias="as", description="See it as a match or as close.")
    ],
) -> PreviewOut:
    """Exactly what a match, or someone close, would see."""
    return await me.preview(session, principal.user, viewer)


@router.get("/v1/me/settings")
async def read_settings(principal: EligibleAccount, session: Session) -> SettingsOut:
    """App settings, Spark, and the rhythm choices asked after onboarding (V3 p. 27)."""
    result = await me.settings(session, principal.user)
    await session.commit()  # the first read stores the defaults
    return result


@router.patch("/v1/me/settings", dependencies=[Writes])
async def patch_settings(data: SettingsIn, principal: EligibleAccount, session: Session) -> SettingsOut:
    """Change only the settings sent."""
    result = await me.update_settings(session, principal.user, data)
    await session.commit()
    return result


@router.post("/v1/me/profile/page", dependencies=[Writes])
async def owner_page(
    data: PageChange,
    principal: EligibleAccount,
    session: Session,
    redis: RedisClient,
    settings: Annotated[Settings, Depends(get_settings)],
) -> OwnerPage:
    result = await change(session, principal.user, redis, settings, data)
    await session.commit()
    return result
