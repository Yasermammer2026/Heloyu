import logging

import pytest
from httpx import AsyncClient

from heloyu.core.logging import RedactingFilter, redact


@pytest.mark.parametrize(
    ("raw", "hidden"),
    [
        ("sign-in failed for Someone.Name+tag@example.com", "Someone.Name+tag@example.com"),
        ("Authorization: Bearer abc.def-ghi", "abc.def-ghi"),
        ("token eyJhbGciOiJFUzI1NiJ9.eyJzdWIiOiJ4In0.c2ln leaked", "eyJhbGciOiJFUzI1NiJ9"),
        ('{"password": "hunter2hunter2"}', "hunter2hunter2"),
        ("refresh_token=r3fr3sh-value&x=1", "r3fr3sh-value"),
        ("date_of_birth: 2001-02-03", "2001-02-03"),
    ],
)
def test_redact_masks_personal_data_and_secrets(raw: str, hidden: str) -> None:
    assert hidden not in redact(raw)


def test_filter_redacts_messages_arguments_and_exceptions() -> None:
    record = logging.LogRecord("t", logging.ERROR, __file__, 1, "user %s failed", ("a@example.com",), None)
    try:
        raise ValueError("secret for b@example.com")
    except ValueError:
        import sys

        record.exc_info = sys.exc_info()
    assert RedactingFilter().filter(record) is True
    assert "a@example.com" not in record.getMessage()
    assert record.exc_text is not None
    assert "b@example.com" not in record.exc_text


async def test_validation_errors_use_the_envelope_and_never_echo_values(client: AsyncClient) -> None:
    response = await client.post(
        "/v1/auth/sign-in", json={"email": "not-an-email", "password": "super secret value"}
    )
    assert response.status_code == 422
    body = response.json()
    assert set(body["error"]) == {"code", "message", "fields", "request_id"}
    assert body["error"]["fields"] == {"email": ["value_error"]}
    assert "super secret value" not in response.text
    assert response.headers["x-request-id"] == body["error"]["request_id"]


async def test_unknown_routes_use_the_envelope(client: AsyncClient) -> None:
    response = await client.get("/v1/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_well_formed_request_ids_are_kept_and_bad_ones_replaced(client: AsyncClient) -> None:
    kept = await client.get("/health", headers={"X-Request-ID": "abc-123_def456"})
    assert kept.headers["x-request-id"] == "abc-123_def456"
    replaced = await client.get("/health", headers={"X-Request-ID": "<script>"})
    assert replaced.headers["x-request-id"] != "<script>"
    assert len(replaced.headers["x-request-id"]) == 32


async def test_unexpected_errors_are_a_generic_500(client: AsyncClient) -> None:
    from fastapi import FastAPI
    from httpx import ASGITransport
    from httpx import AsyncClient as Client

    from heloyu.core.errors import RequestIdMiddleware, install_error_handlers

    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)
    install_error_handlers(app)

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("internal detail for x@example.com")

    async with Client(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://t"
    ) as http:
        response = await http.get("/boom")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "x@example.com" not in response.text
