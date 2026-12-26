"""Redis integration: the shared async client against the test instance."""

import pytest
from redis.asyncio import Redis

from heloyu.infrastructure.cache import get_redis

pytestmark = [pytest.mark.integration, pytest.mark.covers("infrastructure")]


async def test_app_redis_client_round_trip(key_prefix: str, redis_client: Redis) -> None:
    app_client = get_redis()
    await app_client.set(f"{key_prefix}greeting", "مرحبا", ex=60)
    assert await redis_client.get(f"{key_prefix}greeting") == "مرحبا"
    assert 0 < await redis_client.ttl(f"{key_prefix}greeting") <= 60


async def test_missing_key_is_none(key_prefix: str, redis_client: Redis) -> None:
    assert await redis_client.get(f"{key_prefix}absent") is None


async def test_expired_key_disappears(key_prefix: str, redis_client: Redis) -> None:
    await redis_client.set(f"{key_prefix}short", "1", px=50)
    import asyncio

    await asyncio.sleep(0.15)
    assert await redis_client.exists(f"{key_prefix}short") == 0
