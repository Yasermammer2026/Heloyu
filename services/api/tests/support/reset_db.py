"""Reset the test database and test Redis: `python -m tests.support.reset_db` (via `make test-db-reset`).

Refuses to run against anything but the isolated test services (see tests/support/safety.py).
"""

import asyncio
from pathlib import Path

from alembic import command
from alembic.config import Config
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from heloyu.core.config import get_settings
from tests.support.safety import guard_postgres, guard_postgres_server, guard_redis
from tests.support.seed import apply_seeders

API_ROOT = Path(__file__).resolve().parents[2]


async def reset_postgres(url: str) -> None:
    guard_postgres(url)
    engine = create_async_engine(url)
    try:
        async with engine.begin() as connection:
            current = (await connection.execute(text("SELECT current_database()"))).scalar_one()
            guard_postgres_server(str(current))
            await connection.execute(text("DROP SCHEMA public CASCADE"))
            await connection.execute(text("CREATE SCHEMA public"))
    finally:
        await engine.dispose()


def migrate() -> None:
    command.upgrade(Config(str(API_ROOT / "alembic.ini")), "head")


async def seed(url: str) -> None:
    guard_postgres(url)
    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            await apply_seeders(session)
    finally:
        await engine.dispose()


async def flush_redis(url: str) -> None:
    guard_redis(url)
    client = Redis.from_url(url)
    try:
        await client.flushdb()
    finally:
        await client.aclose()


def main() -> None:
    settings = get_settings()
    asyncio.run(reset_postgres(str(settings.database_url)))
    migrate()
    asyncio.run(seed(str(settings.database_url)))
    for url in {
        str(settings.redis_url),
        str(settings.celery_broker_url),
        str(settings.celery_result_backend),
    }:
        asyncio.run(flush_redis(url))
    print("Test database and Redis reset.")


if __name__ == "__main__":
    main()
