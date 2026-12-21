import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import ActiveAccount, EligibleAccount, RestrictableAccount
from heloyu.core.errors import ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.modules.safety import service as safety
from heloyu.modules.safety.schemas import (
    AppealIn,
    BlockedPersonOut,
    BlockIn,
    MyReportOut,
    MyRestrictionOut,
    ReportIn,
    SupportIn,
    SupportOut,
)

router = APIRouter(
    tags=["safety"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429)}
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]


@router.post("/v1/blocks", status_code=status.HTTP_204_NO_CONTENT)
async def block(data: BlockIn, principal: ActiveAccount, session: Session, redis: RedisClient) -> Response:
    """Block someone. Neither person can reach or be shown to the other; they are not told."""
    await safety.block(session, redis, principal.user, data.user_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/v1/blocks/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unblock(user_id: uuid.UUID, principal: EligibleAccount, session: Session) -> Response:
    await safety.unblock(session, principal.user, user_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/v1/me/blocks")
async def my_blocks(principal: EligibleAccount, session: Session) -> list[BlockedPersonOut]:
    return await safety.blocked_people(session, principal.user)


@router.post("/v1/reports", status_code=status.HTTP_201_CREATED)
async def report(
    data: ReportIn, principal: ActiveAccount, session: Session, redis: RedisClient
) -> MyReportOut:
    """Report someone to the safety team. The reported person is never told who reported them."""
    result = await safety.report(session, redis, principal.user, data)
    await session.commit()
    return result


@router.get("/v1/me/reports")
async def my_reports(principal: EligibleAccount, session: Session) -> list[MyReportOut]:
    return await safety.my_reports(session, principal.user)


@router.get("/v1/me/restriction")
async def my_restriction(principal: RestrictableAccount, session: Session) -> MyRestrictionOut:
    result = await safety.my_restriction(session, principal.user)
    await session.commit()
    return result


@router.post("/v1/me/appeal", status_code=status.HTTP_201_CREATED)
async def appeal(data: AppealIn, principal: RestrictableAccount, session: Session) -> MyRestrictionOut:
    result = await safety.appeal(session, principal.user, data.message)
    await session.commit()
    return result


@router.post("/v1/support", status_code=status.HTTP_201_CREATED)
async def ask_support(
    data: SupportIn, principal: RestrictableAccount, session: Session, redis: RedisClient
) -> SupportOut:
    """A message to the Heloyu team; open to restricted accounts and accounts in deletion grace."""
    result = await safety.ask_support(session, redis, principal.user, data)
    await session.commit()
    return result


@router.get("/v1/me/support")
async def my_support(principal: RestrictableAccount, session: Session) -> list[SupportOut]:
    return await safety.my_support(session, principal.user)
