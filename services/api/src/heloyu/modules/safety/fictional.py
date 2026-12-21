"""Development and test only: fictional people to try blocking and reporting on (V3 p. 19).

Heloyu has no people directory and no way to contact strangers, and none is added for this. These people
belong to no one, can never sign in (no auth account) and are marked fictional so later phases never match
them. The router is mounted only outside production, and each request checks the environment again."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import ActiveAccount
from heloyu.core.config import Settings, get_settings
from heloyu.core.errors import ErrorResponse, not_found
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.models import utcnow
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.profiles.models import Profile
from heloyu.modules.safety.schemas import FictionalPersonOut

ALLOWED_ENVIRONMENTS = frozenset({"development", "test"})
NAMES = ("Maya", "Omar")
FICTIONAL_PEOPLE = Limit("fictional_people", 20, 3600)

router = APIRouter(
    tags=["development"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 429)}
)


@router.post("/v1/dev/fictional-people", status_code=status.HTTP_201_CREATED)
async def fictional_people(
    principal: ActiveAccount,
    session: Annotated[AsyncSession, Depends(get_session)],
    redis: Annotated[Redis, Depends(get_redis)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[FictionalPersonOut]:
    """Two new fictional people for this tester to block or report. Not available in production."""
    if settings.environment not in ALLOWED_ENVIRONMENTS:
        raise not_found()
    await enforce(redis, FICTIONAL_PEOPLE, str(principal.user.id))
    people = []
    for name in NAMES:
        person = User(
            id=uuid.uuid4(),
            auth_subject=uuid.uuid4(),  # no auth account exists for it: it can never sign in
            status=AccountStatus.ACTIVE,
            date_of_birth=date(1995, 1, 1),
            adult_attested_at=utcnow(),
            onboarded_at=utcnow(),
            is_fictional=True,
        )
        session.add(person)
        await session.flush()
        session.add(Profile(user_id=person.id, display_name=name))
        people.append(FictionalPersonOut(user_id=person.id, display_name=name))
    await session.commit()
    return people
