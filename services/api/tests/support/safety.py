"""Guards for destructive test operations.

PostgreSQL and Redis have independent guards. Each is called immediately before its own destructive
command (schema drop, FLUSHDB), so a mistake in one can never authorise the other. Both refuse anything
that is not an explicitly configured, local, test-only service on its test port.
"""

import os
from collections.abc import Mapping
from urllib.parse import SplitResult, urlsplit

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "postgres-test", "redis-test", "s3-test"})
TEST_SERVICES = frozenset({"postgres-test", "redis-test", "s3-test"})
DEV_POSTGRES_PORT = 5432
DEV_REDIS_PORT = 6379
DEV_S3_PORT = 8333
REDIS_FLUSH_OPT_IN = "HELOYU_ALLOW_TEST_REDIS_FLUSH"


class UnsafeTargetError(RuntimeError):
    """Raised when a destructive operation would hit a non-test service."""


def _port(env: Mapping[str, str], name: str, default: int | None = None) -> int:
    raw = env.get(name)
    if raw is None or raw == "":
        if default is None:
            raise UnsafeTargetError(
                f"{name} is not set; destructive test operations need an explicit test port"
            )
        return default
    try:
        return int(raw)
    except ValueError as error:
        raise UnsafeTargetError(f"{name}={raw!r} is not a port number") from error


def _common(
    kind: str, url: str, env: Mapping[str, str], test_port_var: str, dev_port_var: str, dev_default: int
) -> SplitResult:
    if env.get("ENVIRONMENT") != "test":
        raise UnsafeTargetError(f"{kind}: ENVIRONMENT must be 'test' (got {env.get('ENVIRONMENT')!r})")
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if host not in LOCAL_HOSTS:
        raise UnsafeTargetError(f"{kind}: host {host!r} is not a local test host")
    test_port = _port(env, test_port_var)
    dev_port = _port(env, dev_port_var, dev_default)
    if test_port == dev_port:
        raise UnsafeTargetError(f"{kind}: {test_port_var} equals the development port {dev_port}")
    # Inside the test compose network the container port is the default, so the service name is enough.
    port = parts.port
    on_test_service = host in TEST_SERVICES
    if not on_test_service and port != test_port:
        raise UnsafeTargetError(
            f"{kind}: port {port} is not the configured test port {test_port_var}={test_port}"
        )
    return parts


def guard_postgres(url: str, env: Mapping[str, str] | None = None) -> None:
    """Allow a destructive PostgreSQL operation only on the local `*_test` database on the test port."""
    env = os.environ if env is None else env
    parts = _common("PostgreSQL", url, env, "TEST_POSTGRES_PORT", "POSTGRES_PORT", DEV_POSTGRES_PORT)
    if not parts.scheme.startswith("postgresql"):
        raise UnsafeTargetError(f"PostgreSQL: unexpected scheme {parts.scheme!r}")
    database = parts.path.lstrip("/")
    if not database.endswith("_test"):
        raise UnsafeTargetError(f"PostgreSQL: database {database!r} does not end with '_test'")


def guard_postgres_server(current_database: str) -> None:
    """Second, server-side check: the connected database itself reports a `_test` name."""
    if not current_database.endswith("_test"):
        raise UnsafeTargetError(f"PostgreSQL: connected to {current_database!r}, not a '_test' database")


def guard_redis(url: str, env: Mapping[str, str] | None = None) -> None:
    """Allow FLUSHDB only on the local test Redis on its test port, with an explicit opt-in."""
    env = os.environ if env is None else env
    parts = _common("Redis", url, env, "TEST_REDIS_PORT", "REDIS_PORT", DEV_REDIS_PORT)
    if parts.scheme not in {"redis", "rediss"}:
        raise UnsafeTargetError(f"Redis: unexpected scheme {parts.scheme!r}")
    if env.get(REDIS_FLUSH_OPT_IN) != "1":
        raise UnsafeTargetError(f"Redis: set {REDIS_FLUSH_OPT_IN}=1 to allow FLUSHDB on the test instance")


def guard_s3(endpoint_url: str, bucket: str, env: Mapping[str, str] | None = None) -> None:
    """Allow writing and deleting objects only in a `*-test` bucket on the local test S3 port."""
    env = os.environ if env is None else env
    parts = _common("S3", endpoint_url, env, "TEST_S3_PORT", "S3_PORT", DEV_S3_PORT)
    if parts.scheme not in {"http", "https"}:
        raise UnsafeTargetError(f"S3: unexpected scheme {parts.scheme!r}")
    if not bucket.endswith("-test"):
        raise UnsafeTargetError(f"S3: bucket {bucket!r} does not end with '-test'")
