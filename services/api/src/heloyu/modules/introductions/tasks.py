import asyncio
import logging

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from heloyu.core.config import get_settings
from heloyu.infrastructure.celery_app import celery_app
from heloyu.infrastructure.email import sender_for
from heloyu.integrations.auth_provider import GoTrueClient
from heloyu.modules.introductions import circles, notices, service
from heloyu.modules.switches.service import is_paused
from heloyu.modules.test_people import service as test_people

logger = logging.getLogger(__name__)


async def _match() -> dict[str, int]:
    settings = get_settings()
    # Fresh clients per run: Celery runs each task in its own event loop.
    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    redis = Redis.from_url(str(settings.redis_url))
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessions() as session:
            expired = await service.sweep(session, settings)
            paused = await is_paused(session, "matching")
        offered = 0 if paused else await service.run(sessions, redis, settings)
        circled = 0 if paused else await circles.run(sessions, redis, settings)
        # Local test people answer straight away (development and test only; nothing in production).
        answered = await test_people.answer_for_test_people(sessions, redis, settings)
        if answered:  # a test person's yes may complete a circle: offer the next seat now, not in a minute
            circled += 0 if paused else await circles.run(sessions, redis, settings)
        return {"expired": expired, "offered": offered, "circles": circled, "test_answers": answered}
    finally:
        await redis.aclose()
        await engine.dispose()


async def _notify() -> int:
    settings = get_settings()
    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    provider = GoTrueClient(settings)  # its own client: nothing shared with another event loop
    try:
        return await notices.send_due(
            async_sessionmaker(engine, expire_on_commit=False), provider, sender_for(settings)
        )
    finally:
        await provider.aclose()
        await engine.dispose()


@celery_app.task(name="introductions.match")  # type: ignore[untyped-decorator]
def match() -> dict[str, int]:
    """Expires what is due, then offers introductions to whoever has waited longest (if matching is on)."""
    done = asyncio.run(_match())
    logger.info("matching pass %s", done)
    return done


@celery_app.task(name="introductions.notify")  # type: ignore[untyped-decorator]
def notify() -> int:
    return asyncio.run(_notify())
