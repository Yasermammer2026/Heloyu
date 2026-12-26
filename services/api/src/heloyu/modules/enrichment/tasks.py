import asyncio
import logging
import uuid

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from heloyu.core.config import get_settings
from heloyu.infrastructure.celery_app import celery_app
from heloyu.modules.enrichment import jobs, service
from heloyu.modules.enrichment.providers import enricher_for

logger = logging.getLogger(__name__)


async def _enrich(user_id: uuid.UUID) -> str:
    settings = get_settings()
    # Fresh clients per run: Celery runs each task in its own event loop.
    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    redis = Redis.from_url(str(settings.redis_url))
    try:
        return await service.run(
            async_sessionmaker(engine, expire_on_commit=False),
            redis,
            enricher_for(settings),
            settings,
            user_id,
        )
    finally:
        await redis.aclose()
        await engine.dispose()


async def _due() -> list[uuid.UUID]:
    settings = get_settings()
    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    try:
        async with async_sessionmaker(engine)() as session:
            return await service.due(session)
    finally:
        await engine.dispose()


@celery_app.task(name=jobs.TASK, acks_late=True)  # type: ignore[untyped-decorator]
def enrich(user_id: str) -> str:
    outcome = asyncio.run(_enrich(uuid.UUID(user_id)))
    logger.info("enrichment %s", outcome)
    return outcome


@celery_app.task(name="enrichment.sweep")  # type: ignore[untyped-decorator]
def sweep() -> int:
    """Enqueues pending jobs whose time has come and jobs whose worker died (expired lease)."""
    due = asyncio.run(_due())
    for user_id in due:
        jobs.enqueue(user_id)
    return len(due)
