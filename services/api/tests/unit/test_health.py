from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.main import create_app


class _Session:
    def __init__(self, fail: bool) -> None:
        self.fail = fail

    async def execute(self, _statement: object) -> None:
        if self.fail:
            raise ConnectionError("database down")


class _Redis:
    def __init__(self, fail: bool) -> None:
        self.fail = fail

    async def ping(self) -> bool:
        if self.fail:
            raise ConnectionError("redis down")
        return True


async def test_health_is_ok(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "heloyu-api", "version": "0.1.0"}


@pytest.mark.parametrize(
    ("db_fails", "redis_fails", "code", "body"),
    [
        (False, False, 200, {"status": "ok", "database": "ok", "redis": "ok"}),
        (True, False, 503, {"status": "error", "database": "error", "redis": "ok"}),
        (False, True, 503, {"status": "error", "database": "ok", "redis": "error"}),
    ],
)
async def test_readiness_reports_each_dependency(
    db_fails: bool, redis_fails: bool, code: int, body: dict[str, str]
) -> None:
    app = create_app()

    async def session() -> AsyncIterator[_Session]:
        yield _Session(db_fails)

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_redis] = lambda: _Redis(redis_fails)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.get("/health/ready")
    assert response.status_code == code
    assert response.json() == body
