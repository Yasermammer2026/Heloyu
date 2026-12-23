"""Integration fixtures: real PostgreSQL and Redis from compose.test.yaml.

These tests are required. If the test environment is missing they fail (never skip), with instructions.
"""

import asyncio
import os
import uuid
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import pytest
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from heloyu.core.auth import jwks_cache
from heloyu.core.config import Settings, get_settings
from heloyu.infrastructure import cache, db
from heloyu.integrations.auth_provider import gotrue
from tests.support.safety import UnsafeTargetError, guard_postgres, guard_s3

if TYPE_CHECKING:
    from httpx import AsyncClient

HOW_TO = "Run `make test-integration` (it starts compose.test.yaml), or `make test-env-up` first."


def pytest_configure(config: pytest.Config) -> None:
    """Under pytest-xdist, each worker runs against its own database and Redis database
    (tests/support/workers.py), prepared before any test or fixture touches a service."""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if worker and os.environ.get("ENVIRONMENT") == "test":
        from tests.support.workers import prepare

        try:
            prepare(worker)
        except UnsafeTargetError as error:
            raise pytest.UsageError(f"Refusing to prepare worker {worker}: {error}") from error


async def _probe(settings: Settings) -> None:
    engine = create_async_engine(str(settings.database_url))
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    finally:
        await engine.dispose()
    client = Redis.from_url(str(settings.redis_url), socket_connect_timeout=3)
    try:
        await client.ping()
    finally:
        await client.aclose()


@pytest.fixture(scope="session", autouse=True)
def test_settings() -> Settings:
    if os.environ.get("ENVIRONMENT") != "test":
        pytest.fail(f"Integration tests need ENVIRONMENT=test. {HOW_TO}", pytrace=False)
    get_settings.cache_clear()
    settings = get_settings()
    try:
        guard_postgres(str(settings.database_url))  # not destructive here: proves we target the test DB
        guard_s3(settings.s3_endpoint_url, settings.s3_bucket)  # tests upload and delete photos
    except UnsafeTargetError as error:
        pytest.fail(f"Refusing to run integration tests: {error}", pytrace=False)
    try:
        asyncio.run(asyncio.wait_for(_probe(settings), timeout=10))
    except Exception as error:
        pytest.fail(f"Test PostgreSQL/Redis unreachable ({error!r}). {HOW_TO}", pytrace=False)
    return settings


@pytest.fixture(autouse=True)
async def _fresh_clients() -> AsyncIterator[None]:
    """Cached engines/clients are bound to one event loop; give each test its own and close them after."""
    cached_clients = (db.get_engine, db.get_sessionmaker, cache.get_redis, gotrue.get_auth_provider)
    for cached in cached_clients:
        cached.cache_clear()
    jwks_cache.clear()
    yield
    if db.get_engine.cache_info().currsize:
        await db.get_engine().dispose()
    if cache.get_redis.cache_info().currsize:
        await cache.get_redis().aclose()
    if gotrue.get_auth_provider.cache_info().currsize:
        await gotrue.get_auth_provider().aclose()
    for cached in cached_clients:
        cached.cache_clear()


@pytest.fixture
async def engine(test_settings: Settings) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(str(test_settings.database_url))
    yield engine
    await engine.dispose()


@pytest.fixture
async def retire_new_people(engine: AsyncEngine) -> AsyncIterator[None]:
    """After the test, the accounts it created leave matching (status restricted). Ranking keeps only the
    best 50, and each worker's database keeps every earlier test's people: without this, the pair a later
    test looks for can be crowded out of the top 50 by equally good leftovers, more so on fewer workers.
    Use it in modules whose tests make matchable people."""
    async with engine.connect() as connection:
        started = await connection.scalar(text("SELECT now()"))
    yield
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "UPDATE match_requests SET state = 'cancelled', paused_reason = NULL"
                " WHERE state IN ('waiting', 'paused')"
                " AND user_id IN (SELECT id FROM users WHERE created_at >= :started)"
            ),
            {"started": started},
        )  # a pass takes the longest-waiting 200 first: leftovers would fill it
        await connection.execute(
            text("UPDATE users SET status = 'restricted' WHERE created_at >= :started AND status = 'active'"),
            {"started": started},
        )


@pytest.fixture
async def db_session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """A session whose work is always rolled back, so tests leave no rows behind."""
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()


@pytest.fixture
def key_prefix() -> str:
    return f"test:{uuid.uuid4().hex}:"


@pytest.fixture
async def redis_client(test_settings: Settings, key_prefix: str) -> AsyncIterator[Redis]:
    """Test Redis client; every key under this test's prefix is deleted afterwards."""
    client = Redis.from_url(str(test_settings.redis_url), decode_responses=True)
    yield client
    keys = [key async for key in client.scan_iter(f"{key_prefix}*")]
    if keys:
        await client.delete(*keys)
    await client.aclose()


@pytest.fixture
def free_port() -> int:
    """A local port with nothing listening, for failure-scenario tests."""
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = int(probe.getsockname()[1])
    return port


@pytest.fixture
async def api() -> AsyncIterator["AsyncClient"]:
    """The app in-process against the real test services. Each test gets its own client address, so per-IP
    rate limits from one test never affect another."""
    from httpx import ASGITransport, AsyncClient

    from heloyu.main import create_app

    address = f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"
    transport = ASGITransport(app=create_app(), client=(address, 40000))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
