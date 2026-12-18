"""Root test configuration.

Outside the explicit test environment (ENVIRONMENT=test, set by `make test-integration`), every service URL
is pointed at a closed local port before the application is imported. Unit tests therefore can never reach
the development database or Redis, even if a developer's shell exports their URLs.
"""

import os

if os.environ.get("ENVIRONMENT") != "test":
    _closed = "127.0.0.1:1"
    os.environ.update(
        {
            "ENVIRONMENT": "development",
            "DATABASE_URL": f"postgresql+asyncpg://unit:unit@{_closed}/unit_tests_no_db",
            "REDIS_URL": f"redis://{_closed}/0",
            "CELERY_BROKER_URL": f"redis://{_closed}/1",
            "CELERY_RESULT_BACKEND": f"redis://{_closed}/2",
        }
    )

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    from heloyu.main import create_app

    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test") as http:
        yield http
