"""The destructive-operation guards must refuse every non-test target."""

import pytest

from tests.support.reset_db import flush_redis, reset_postgres
from tests.support.safety import (
    REDIS_FLUSH_OPT_IN,
    UnsafeTargetError,
    guard_postgres,
    guard_postgres_server,
    guard_redis,
    guard_s3,
)

TEST_ENV = {
    "ENVIRONMENT": "test",
    "TEST_POSTGRES_PORT": "25432",
    "TEST_REDIS_PORT": "26379",
    "TEST_S3_PORT": "18333",
    REDIS_FLUSH_OPT_IN: "1",
}
PG_OK = "postgresql+asyncpg://heloyu_test:x@127.0.0.1:25432/heloyu_test"
REDIS_OK = "redis://127.0.0.1:26379/0"


def test_guards_accept_the_local_test_services() -> None:
    guard_postgres(PG_OK, TEST_ENV)
    guard_redis(REDIS_OK, TEST_ENV)
    guard_postgres("postgresql+asyncpg://u:p@postgres-test:5432/heloyu_test", TEST_ENV)
    guard_redis("redis://redis-test:6379/1", TEST_ENV)
    guard_s3("http://127.0.0.1:18333", "heloyu-test", TEST_ENV)
    guard_s3("http://s3-test:8333", "heloyu-test", TEST_ENV)


@pytest.mark.parametrize(
    ("endpoint", "bucket", "env_changes", "reason"),
    [
        ("http://127.0.0.1:18333", "heloyu-test", {"ENVIRONMENT": "development"}, "ENVIRONMENT"),
        ("http://127.0.0.1:8333", "heloyu-test", {}, "port"),  # the dev S3
        ("http://s3:8333", "heloyu-test", {}, "host"),  # dev compose service
        ("https://s3.eu-west-1.amazonaws.com", "heloyu-test", {}, "host"),
        ("http://127.0.0.1:18333", "heloyu-local", {}, "-test"),  # dev bucket on the test port
        ("ftp://127.0.0.1:18333", "heloyu-test", {}, "scheme"),
        ("http://127.0.0.1:18333", "heloyu-test", {"TEST_S3_PORT": ""}, "TEST_S3_PORT"),
        ("http://127.0.0.1:18333", "heloyu-test", {"S3_PORT": "18333"}, "development port"),
    ],
)
def test_s3_guard_refuses(endpoint: str, bucket: str, env_changes: dict[str, str], reason: str) -> None:
    with pytest.raises(UnsafeTargetError, match=reason):
        guard_s3(endpoint, bucket, {**TEST_ENV, **env_changes})


@pytest.mark.parametrize(
    ("url", "env_changes", "reason"),
    [
        (PG_OK, {"ENVIRONMENT": "development"}, "ENVIRONMENT"),
        (PG_OK, {"ENVIRONMENT": "production"}, "ENVIRONMENT"),
        ("postgresql+asyncpg://heloyu:x@127.0.0.1:5432/heloyu", {}, "port"),  # the dev database
        ("postgresql+asyncpg://heloyu:x@127.0.0.1:25432/heloyu", {}, "_test"),  # right port, dev name
        ("postgresql+asyncpg://heloyu:x@db.example.com:25432/heloyu_test", {}, "host"),
        ("postgresql+asyncpg://heloyu:x@postgres:5432/heloyu_test", {}, "host"),  # dev compose service
        ("mysql://heloyu:x@127.0.0.1:25432/heloyu_test", {}, "scheme"),
        (PG_OK, {"TEST_POSTGRES_PORT": ""}, "TEST_POSTGRES_PORT"),
        (PG_OK, {"TEST_POSTGRES_PORT": "abc"}, "port number"),
        (PG_OK, {"POSTGRES_PORT": "25432"}, "development port"),
    ],
)
def test_postgres_guard_refuses(url: str, env_changes: dict[str, str], reason: str) -> None:
    with pytest.raises(UnsafeTargetError, match=reason):
        guard_postgres(url, {**TEST_ENV, **env_changes})


@pytest.mark.parametrize(
    ("url", "env_changes", "reason"),
    [
        (REDIS_OK, {"ENVIRONMENT": "development"}, "ENVIRONMENT"),
        ("redis://127.0.0.1:6379/0", {}, "port"),  # the dev Redis
        ("redis://redis:6379/0", {}, "host"),  # dev compose service
        ("redis://cache.example.com:26379/0", {}, "host"),
        ("http://127.0.0.1:26379/0", {}, "scheme"),
        (REDIS_OK, {REDIS_FLUSH_OPT_IN: ""}, REDIS_FLUSH_OPT_IN),
        (REDIS_OK, {"TEST_REDIS_PORT": ""}, "TEST_REDIS_PORT"),
        (REDIS_OK, {"REDIS_PORT": "26379"}, "development port"),
    ],
)
def test_redis_guard_refuses(url: str, env_changes: dict[str, str], reason: str) -> None:
    with pytest.raises(UnsafeTargetError, match=reason):
        guard_redis(url, {**TEST_ENV, **env_changes})


def test_guards_are_independent() -> None:
    """A valid Redis setup never authorises PostgreSQL, and vice versa."""
    with pytest.raises(UnsafeTargetError):
        guard_postgres(REDIS_OK.replace("redis", "postgresql+asyncpg", 1), TEST_ENV)
    env_without_redis_opt_in = {k: v for k, v in TEST_ENV.items() if k != REDIS_FLUSH_OPT_IN}
    guard_postgres(PG_OK, env_without_redis_opt_in)
    with pytest.raises(UnsafeTargetError):
        guard_redis(REDIS_OK, env_without_redis_opt_in)


def test_server_side_check_rejects_non_test_database() -> None:
    guard_postgres_server("heloyu_test")
    with pytest.raises(UnsafeTargetError):
        guard_postgres_server("heloyu")


async def test_reset_refuses_before_connecting(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in TEST_ENV.items():
        monkeypatch.setenv(key, value)
    # Development targets: the guards must raise before any connection is attempted.
    with pytest.raises(UnsafeTargetError):
        await reset_postgres("postgresql+asyncpg://heloyu:x@127.0.0.1:5432/heloyu")
    with pytest.raises(UnsafeTargetError):
        await flush_redis("redis://127.0.0.1:6379/0")
