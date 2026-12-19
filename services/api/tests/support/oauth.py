"""Drives the test-only external sign-in: API authorize URL -> GoTrue -> mock provider -> callback code.

Plays the part of the phone's browser. The mock provider (infrastructure/test/mock-oauth/server.py) is
reachable as oauth-mock-test inside the compose network and on TEST_OAUTH_MOCK_URL from the host.
"""

import base64
import hashlib
import os
import secrets
import urllib.parse
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class CallbackResult:
    code: str | None
    error: str | None
    verifier: str


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


async def queue_identity(claims: dict[str, object]) -> None:
    mock = os.environ["TEST_OAUTH_MOCK_URL"]
    async with httpx.AsyncClient(timeout=10) as client:
        (await client.post(f"{mock}/_next", json=claims)).raise_for_status()


async def browser_sign_in(
    api: httpx.AsyncClient, claims: dict[str, object], provider: str = "keycloak"
) -> CallbackResult:
    verifier, challenge = pkce_pair()
    await queue_identity(claims)
    started = await api.get(f"/v1/auth/oauth/{provider}/authorize", params={"code_challenge": challenge})
    assert started.status_code == 200, started.text
    url = started.json()["authorize_url"]
    mock = os.environ["TEST_OAUTH_MOCK_URL"]
    async with httpx.AsyncClient(timeout=10) as browser:
        for _ in range(5):
            response = await browser.get(url)
            location = response.headers.get("location")
            assert location, f"no redirect from {url}: {response.status_code} {response.text[:200]}"
            if location.startswith("heloyu://"):
                query = urllib.parse.parse_qs(urllib.parse.urlparse(location).query)
                return CallbackResult(
                    code=query.get("code", [None])[0],
                    error=query.get("error_code", [None])[0],
                    verifier=verifier,
                )
            url = location.replace("http://oauth-mock-test:8080", mock)
    raise AssertionError("sign-in did not return to the app")
