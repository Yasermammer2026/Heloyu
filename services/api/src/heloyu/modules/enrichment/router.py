from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import EligibleAccount
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.modules.enrichment import jobs
from heloyu.modules.enrichment import service as enrichment
from heloyu.modules.enrichment.schemas import AiProfileOut, ConsentIn
from heloyu.modules.enrichment.vocabulary import Category

router = APIRouter(
    tags=["ai profile"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 422, 429)}
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
AppSettings = Annotated[Settings, Depends(get_settings)]
ValuePath = Annotated[str, Path(min_length=2, max_length=32, pattern=r"^[a-z][a-z_]{1,31}$")]
AI_PROFILE_WRITES = Limit("ai_profile_write", 60, 3600)


async def _limit_writes(principal: EligibleAccount, redis: RedisClient) -> None:
    await enforce(redis, AI_PROFILE_WRITES, str(principal.user.id))


Writes = Depends(_limit_writes)


@router.get("/v1/me/ai-profile")
async def read_ai_profile(
    principal: EligibleAccount, session: Session, settings: AppSettings
) -> AiProfileOut:
    """Whether AI help is on, how it's going, and its suggestions. Only the owner sees them."""
    return await enrichment.ai_profile_out(session, principal.user, settings)


@router.put("/v1/me/ai-profile/notice", dependencies=[Writes])
async def set_ai_profile_consent(
    data: ConsentIn, principal: EligibleAccount, session: Session, settings: AppSettings
) -> AiProfileOut:
    """Acknowledge this version, or stop new introductions and erase derived data."""
    from heloyu.core.errors import conflict
    from heloyu.modules.accounts.models import AccountStatus

    if principal.user.status == AccountStatus.ONBOARDING:
        raise conflict("promise_required", "Agree on the promise screen first.")
    if not data.enabled:
        from sqlalchemy import delete

        from heloyu.modules.introductions.service import withdraw
        from heloyu.modules.questions.models import ProfileAnswer, Prompt

        await withdraw(session, None, principal.user.id)
        await session.execute(delete(Prompt).where(Prompt.user_id == principal.user.id))
        if data.delete_answers:
            from sqlalchemy import update

            from heloyu.modules.profiles.models import Preferences

            await session.execute(
                update(Preferences).where(Preferences.user_id == principal.user.id).values(frequency=None)
            )
            await session.execute(delete(ProfileAnswer).where(ProfileAnswer.user_id == principal.user.id))
    wanted = await enrichment.set_consent(session, principal.user, data.enabled)
    await session.commit()
    if wanted:
        jobs.enqueue(principal.user.id)
    return await enrichment.ai_profile_out(session, principal.user, settings)


@router.delete(
    "/v1/me/ai-profile/suggestions/{category}/{value}",
    dependencies=[Writes],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_suggestion(
    category: Category, value: ValuePath, principal: EligibleAccount, session: Session
) -> Response:
    """Remove one suggestion. It stays removed, even after later suggestions."""
    await enrichment.remove_item(session, principal.user, category, value)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/v1/me/ai-profile/suggestions/{category}/{value}",
    dependencies=[Writes],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def restore_suggestion(
    category: Category, value: ValuePath, principal: EligibleAccount, session: Session
) -> Response:
    """Undo a removal."""
    await enrichment.restore_item(session, principal.user, category, value)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
