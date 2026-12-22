"""Readiness against real PostgreSQL and Redis, including real connection failures."""

from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.main import create_app

pytestmark = [pytest.mark.integration, pytest.mark.covers("health")]


async def _get(
    app_overrides: dict[Callable[..., Any], Callable[..., Any]] | None = None,
) -> tuple[int, object]:
    app = create_app()
    app.dependency_overrides.update(app_overrides or {})
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.get("/health/ready")
    return response.status_code, response.json()


async def test_ready_with_real_database_and_redis() -> None:
    assert await _get() == (200, {"status": "ok", "database": "ok", "redis": "ok"})


async def test_health_does_not_need_dependencies() -> None:
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test") as http:
        response = await http.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


async def test_ready_is_503_when_redis_is_unreachable(free_port: int) -> None:
    dead = Redis.from_url(f"redis://127.0.0.1:{free_port}/0", socket_connect_timeout=1)
    try:
        code, body = await _get({get_redis: lambda: dead})
    finally:
        await dead.aclose()
    assert (code, body) == (503, {"status": "error", "database": "ok", "redis": "error"})


async def test_ready_is_503_when_database_is_unreachable(free_port: int) -> None:
    engine = create_async_engine(
        f"postgresql+asyncpg://nobody:nothing@127.0.0.1:{free_port}/none_test",
        connect_args={"timeout": 2},
    )

    async def dead_session() -> AsyncIterator[AsyncSession]:
        async with async_sessionmaker(engine)() as session:
            yield session

    try:
        code, body = await _get({get_session: dead_session})
    finally:
        await engine.dispose()
    assert (code, body) == (503, {"status": "error", "database": "error", "redis": "ok"})
