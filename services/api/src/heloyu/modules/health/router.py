from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu import __version__
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session

router = APIRouter(prefix="/health", tags=["health"])

CheckStatus = Literal["ok", "error"]


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "heloyu-api"
    version: str = __version__


class Readiness(BaseModel):
    status: CheckStatus
    database: CheckStatus
    redis: CheckStatus


@router.get("")
async def health() -> Health:
    """Liveness: the process is up. Never touches dependencies."""
    return Health()


@router.get("/ready")
async def ready(
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> Readiness:
    """Readiness: PostgreSQL and Redis both answer."""
    database = await _check(lambda: session.execute(text("SELECT 1")))
    cache = await _check(lambda: redis.ping())
    overall: CheckStatus = "ok" if database == cache == "ok" else "error"
    if overall != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Readiness(status=overall, database=database, redis=cache)


async def _check(probe: Callable[[], Awaitable[object]]) -> CheckStatus:
    try:
        await probe()
    except Exception:
        return "error"
    return "ok"
