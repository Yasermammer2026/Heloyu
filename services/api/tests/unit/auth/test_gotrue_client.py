import base64
import json
from typing import Any

import httpx
import jwt
import pytest

from heloyu.core.config import Settings
from heloyu.integrations.auth_provider import (
    AuthProviderError,
    AuthProviderUnavailableError,
    GoTrueClient,
)

SERVICE_KEY = base64.urlsafe_b64encode(b"k" * 32).rstrip(b"=").decode()
USER_ID = "11111111-1111-1111-1111-111111111111"
USER: dict[str, Any] = {
    "id": USER_ID,
    "email": "a@example.com",
    "email_confirmed_at": "2026-12-19T10:00:00Z",
    "identities": [{"provider": "email"}, {"provider": "google"}],
    "created_at": "2026-12-19T09:00:00Z",
}


def client(handler: httpx.MockTransport, **overrides: Any) -> GoTrueClient:
    settings = Settings(
        _env_file=None, auth_url="http://auth.test", auth_service_key=SERVICE_KEY, **overrides
    )
    return GoTrueClient(settings, transport=handler)


async def test_admin_calls_carry_a_short_service_token_with_the_service_kid() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"users": [USER | {"email": "other-a@example.com"}, USER]})

    gotrue = client(httpx.MockTransport(handler))
    found = await gotrue.find_user_by_email(" A@Example.com ")
    assert found is not None
    assert found.id == USER_ID
    assert found.email_confirmed
    assert found.providers == ("email", "google")
    token = seen[0].headers["Authorization"].removeprefix("Bearer ")
    assert jwt.get_unverified_header(token)["kid"] == "heloyu-api-service"
    claims = jwt.decode(token, b"k" * 32, algorithms=["HS256"])
    assert claims["role"] == "service_role"
    assert claims["exp"] - claims["iat"] == 60
    assert seen[0].url.params["filter"] == "a@example.com"
    await gotrue.aclose()


async def test_find_user_requires_an_exact_email_match() -> None:
    gotrue = client(
        httpx.MockTransport(
            lambda r: httpx.Response(200, json={"users": [USER | {"email": "xa@example.com"}]})
        )
    )
    assert await gotrue.find_user_by_email("a@example.com") is None


async def test_errors_map_to_provider_codes() -> None:
    gotrue = client(
        httpx.MockTransport(
            lambda r: httpx.Response(400, json={"error_code": "invalid_credentials", "msg": "no"})
        )
    )
    with pytest.raises(AuthProviderError) as raised:
        await gotrue.sign_in_password("a@example.com", "pw")
    assert raised.value.code == "invalid_credentials"
    assert raised.value.status == 400


async def test_non_json_errors_still_map() -> None:
    gotrue = client(httpx.MockTransport(lambda r: httpx.Response(403, text="nope")))
    with pytest.raises(AuthProviderError) as raised:
        await gotrue.refresh("token")
    assert raised.value.code == "http_403"


@pytest.mark.parametrize("response", [httpx.Response(502), httpx.Response(500, json={})])
async def test_server_errors_mean_unavailable(response: httpx.Response) -> None:
    gotrue = client(httpx.MockTransport(lambda r: response))
    with pytest.raises(AuthProviderUnavailableError):
        await gotrue.jwks()


async def test_network_errors_mean_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(AuthProviderUnavailableError):
        await client(httpx.MockTransport(handler)).get_user("x")


async def test_admin_calls_without_a_service_key_are_unavailable() -> None:
    settings = Settings(_env_file=None, auth_service_key="")
    gotrue = GoTrueClient(settings, transport=httpx.MockTransport(lambda r: httpx.Response(200)))
    with pytest.raises(AuthProviderUnavailableError, match="AUTH_SERVICE_KEY"):
        await gotrue.delete_user("x")


async def test_user_flows_send_the_expected_requests() -> None:
    seen: list[tuple[str, str, dict[str, object]]] = []
    session = {"access_token": "at", "refresh_token": "rt", "expires_in": 900, "user": USER}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        seen.append(
            (
                request.method,
                request.url.path + ("?" + request.url.query.decode() if request.url.query else ""),
                body,
            )
        )
        if request.url.path == "/admin/generate_link":
            return httpx.Response(200, json=USER | {"hashed_token": "h", "email_otp": "123456"})
        if request.url.path in {"/logout", "/user"} or (
            request.method in {"DELETE", "PUT"} and "admin" in request.url.path
        ):
            return httpx.Response(204)
        if request.url.path == "/admin/users" and request.method == "POST":
            return httpx.Response(200, json=USER)
        return httpx.Response(200, json=session)

    gotrue = client(httpx.MockTransport(handler))
    link = await gotrue.generate_link("signup", "a@example.com", password="pw", data={"language": "ar"})
    assert (link.hashed_token, link.email_otp) == ("h", "123456")
    assert (await gotrue.verify_otp("signup", "a@example.com", "123456")).access_token == "at"
    assert (await gotrue.exchange_code("code", "verifier")).refresh_token == "rt"
    await gotrue.logout("at", "global")
    await gotrue.update_password("at", "new password")
    await gotrue.set_banned(USER_ID, True)
    await gotrue.set_banned(USER_ID, False)
    await gotrue.delete_user(USER_ID)
    assert (await gotrue.create_user("a@example.com", "pw", email_confirm=True)).email == "a@example.com"
    paths = [path for _, path, _ in seen]
    assert "/token?grant_type=pkce" in paths
    assert "/logout?scope=global" in paths
    assert seen[0][2] == {
        "type": "signup",
        "email": "a@example.com",
        "password": "pw",
        "data": {"language": "ar"},
    }
    bans = [
        body["ban_duration"]
        for method, path, body in seen
        if method == "PUT" and path.startswith("/admin/users/")
    ]
    assert bans == ["876000h", "none"]


def test_authorize_url_uses_the_public_url_and_app_redirect() -> None:
    gotrue = client(
        httpx.MockTransport(lambda r: httpx.Response(200)), auth_public_url="http://localhost:9999/"
    )
    url = gotrue.authorize_url("google", "c" * 43)
    assert url.startswith(
        "http://localhost:9999/authorize?provider=google&redirect_to=heloyu%3A%2F%2Fauth%2Fcallback"
    )
    assert "code_challenge_method=s256" in url
