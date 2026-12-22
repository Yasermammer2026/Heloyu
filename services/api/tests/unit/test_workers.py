"""Parallel integration workers get their own test database and Redis database; the guards still hold."""

import asyncio

import pytest

from tests.support import workers
from tests.support.safety import REDIS_FLUSH_OPT_IN, UnsafeTargetError

TEST_ENV = {
    "ENVIRONMENT": "test",
    "TEST_POSTGRES_PORT": "25432",
    "TEST_REDIS_PORT": "26379",
    REDIS_FLUSH_OPT_IN: "1",
}
PG = "postgresql+asyncpg://heloyu_test:x@127.0.0.1:25432/heloyu_test"
REDIS = "redis://127.0.0.1:26379/0"


@pytest.fixture(autouse=True)
def test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in TEST_ENV.items():
        monkeypatch.setenv(key, value)


def test_each_worker_gets_its_own_database_and_redis_database() -> None:
    assert workers.worker_urls(PG, REDIS, "gw0") == (
        "postgresql+asyncpg://heloyu_test:x@127.0.0.1:25432/heloyu_gw0_test",
        f"redis://127.0.0.1:26379/{workers.FIRST_WORKER_REDIS_DB}",
    )
    database, redis = workers.worker_urls(PG, REDIS, "gw3")
    assert database.endswith("/heloyu_gw3_test")
    assert redis.endswith(f"/{workers.FIRST_WORKER_REDIS_DB + 3}")
    # Worker databases never collide with the shared app, broker and result databases (0 to 2).
    assert workers.FIRST_WORKER_REDIS_DB > 2


@pytest.mark.parametrize("name", ["", "gw", "worker1", "gw-1", "gw12", "gw123", "../gw1", "gw1;drop"])
def test_unexpected_worker_names_are_refused(name: str) -> None:
    with pytest.raises(UnsafeTargetError):
        workers.worker_urls(PG, REDIS, name)


@pytest.mark.parametrize(
    "database_url",
    [
        "postgresql+asyncpg://heloyu:x@127.0.0.1:5432/heloyu",  # development
        "postgresql+asyncpg://heloyu:x@db.example.com:25432/heloyu_test",  # not local
        "postgresql+asyncpg://heloyu_test:x@127.0.0.1:5432/heloyu_test",  # the development port
    ],
)
def test_worker_databases_derive_only_from_the_local_test_database(database_url: str) -> None:
    with pytest.raises(UnsafeTargetError):
        workers.worker_urls(database_url, REDIS, "gw0")


def test_outside_the_test_environment_nothing_is_derived(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "development")
    with pytest.raises(UnsafeTargetError):
        workers.worker_urls(PG, REDIS, "gw0")


@pytest.mark.parametrize(
    "worker_url",
    [
        PG,  # the shared test database itself
        "postgresql+asyncpg://heloyu_test:x@127.0.0.1:25432/other_test",
        "postgresql+asyncpg://heloyu_test:x@127.0.0.1:25432/heloyu_gw1",  # no _test suffix
    ],
)
def test_only_worker_test_databases_are_created(worker_url: str) -> None:
    with pytest.raises(UnsafeTargetError):
        asyncio.run(workers.create_database(PG, worker_url))
