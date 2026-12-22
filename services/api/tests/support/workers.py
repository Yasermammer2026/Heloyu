"""Parallel integration tests (pytest-xdist): each worker gets its own test database and Redis database.

Worker `gwN` uses PostgreSQL database `heloyu_gwN_test` (created, reset, migrated and seeded when the worker
starts) and Redis database `FIRST_WORKER_REDIS_DB + N` (flushed at start). GoTrue, Mailpit and S3 stay shared:
tests use unique addresses and object keys there. Every destructive step goes through the same guards as
`make test-db-reset` (tests/support/safety.py), plus a check that the name is a worker name. Tests that need
the shared Celery broker run alone, outside xdist (marker `serial`).
"""

import asyncio
import os
import re
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from tests.support.safety import UnsafeTargetError, guard_postgres, guard_postgres_server, guard_redis

WORKER = re.compile(r"^gw(\d{1,2})$")
# Databases 0 to 2 are the app, broker and result databases of the serial suite and the test API.
FIRST_WORKER_REDIS_DB = 4
MAX_WORKERS = 12  # Redis has 16 databases by default


def worker_number(worker: str) -> int:
    match = WORKER.match(worker)
    if not match or int(match.group(1)) >= MAX_WORKERS:
        raise UnsafeTargetError(f"unexpected xdist worker name {worker!r}")
    return int(match.group(1))


def worker_urls(database_url: str, redis_url: str, worker: str) -> tuple[str, str]:
    """Worker database and Redis URLs, derived from the shared test URLs (both must pass the guards)."""
    number = worker_number(worker)
    guard_postgres(database_url)
    database = urlsplit(database_url)
    base = database.path.lstrip("/").removesuffix("_test")
    worker_database = urlunsplit(database._replace(path=f"/{base}_gw{number}_test"))
    cache = urlsplit(redis_url)
    worker_redis = urlunsplit(cache._replace(path=f"/{FIRST_WORKER_REDIS_DB + number}"))
    guard_postgres(worker_database)
    return worker_database, worker_redis


async def create_database(shared_url: str, worker_url: str) -> None:
    """Creates the worker database if it doesn't exist (from a connection to the shared test database)."""
    guard_postgres(shared_url)
    guard_postgres(worker_url)
    name = urlsplit(worker_url).path.lstrip("/")
    if not re.fullmatch(r"[a-z0-9_]+_gw\d{1,2}_test", name):
        raise UnsafeTargetError(f"PostgreSQL: {name!r} is not a worker test database")
    engine = create_async_engine(shared_url, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            guard_postgres_server(
                str((await connection.execute(text("SELECT current_database()"))).scalar_one())
            )
            exists = await connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
            )
            if not exists:
                await connection.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        await engine.dispose()


def prepare(worker: str) -> None:
    """Points this process at the worker's own database and Redis, then resets, migrates and seeds them."""
    from tests.support import reset_db

    shared_database, shared_redis = os.environ["DATABASE_URL"], os.environ["REDIS_URL"]
    database, redis = worker_urls(shared_database, shared_redis, worker)
    guard_redis(redis)
    asyncio.run(create_database(shared_database, database))
    os.environ["DATABASE_URL"] = database
    os.environ["REDIS_URL"] = redis
    from heloyu.core.config import get_settings

    get_settings.cache_clear()
    asyncio.run(reset_db.reset_postgres(database))
    reset_db.migrate()
    asyncio.run(reset_db.seed(database))
    asyncio.run(reset_db.flush_redis(redis))
    get_settings.cache_clear()
