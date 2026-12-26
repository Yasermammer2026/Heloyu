"""Run the privacy sweep (exports, deletions, retention) in-process against the test services."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.core.config import Settings
from heloyu.infrastructure.storage import get_storage
from heloyu.integrations.auth_provider import get_auth_provider
from heloyu.modules.privacy import service as privacy


async def sweep(engine: AsyncEngine, settings: Settings, now: Any = None) -> dict[str, int]:
    provider = get_auth_provider()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as db:
            return await privacy.sweep(db, get_storage(), provider, settings, now=now)
    finally:
        await provider.aclose()
