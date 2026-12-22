"""Candidates for one person: cache first, else compute from PostgreSQL with the engine."""

import uuid
from datetime import datetime

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.infrastructure.models import utcnow
from heloyu.modules.matching import cache, service
from heloyu.modules.matching.engine.rank import Ranked, rank
from heloyu.modules.matching.engine.rules import BASELINE, Weights


async def ranked_for(
    session: AsyncSession,
    redis: Redis,
    user_id: uuid.UUID,
    format: str,
    now: datetime | None = None,
    weights: Weights = BASELINE,
) -> list[Ranked]:
    """Best candidates first. Empty when the person can't be matched now (not ready, paused...)."""
    now = now or utcnow()
    me = (await service.load_people(session, [user_id], now)).get(user_id)
    if me is None or not me.ready or me.paused or format not in me.free_formats:
        return []
    cached = await cache.read(redis, me, format)
    if cached is not None:
        return cached
    others = await service.load_people(session, await service.candidate_ids(session, me, format), now)
    ranked = rank(me, list(others.values()), format, now, weights)
    await cache.write(redis, me, format, ranked)
    return ranked
