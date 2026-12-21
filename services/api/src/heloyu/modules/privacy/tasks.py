import asyncio
import logging

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from heloyu.core.config import get_settings
from heloyu.infrastructure.celery_app import celery_app
from heloyu.infrastructure.storage import get_storage
from heloyu.integrations.auth_provider import get_auth_provider
from heloyu.modules.privacy.service import sweep

logger = logging.getLogger(__name__)


async def _run() -> dict[str, int]:
    settings = get_settings()
    # A fresh engine per run: Celery runs each task in its own event loop.
    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    provider = get_auth_provider()
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            return await sweep(session, get_storage(), provider, settings)
    finally:
        await provider.aclose()
        await engine.dispose()


@celery_app.task(name="privacy.sweep")  # type: ignore[untyped-decorator]
def retention_sweep() -> dict[str, int]:
    """Expires exports, completes due deletions, lifts ended restrictions, purges old safety free text
    and audit events (periods are settings; proposals pending legal review)."""
    done = asyncio.run(_run())
    logger.info("retention sweep %s", done)
    return done
