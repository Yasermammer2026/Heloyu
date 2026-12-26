from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.modules.switches.models import FeatureSwitch


async def is_paused(session: AsyncSession, name: str) -> bool:
    switch = await session.get(FeatureSwitch, name)
    return switch is not None and switch.paused
