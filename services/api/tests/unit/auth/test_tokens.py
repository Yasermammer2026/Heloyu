"""Access-token verification with a locally generated ES256 key standing in for GoTrue's."""

import time
import uuid
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from heloyu.core.auth import JwksCache, jwks_cache, verify_access_token
from heloyu.core.config import Settings
from heloyu.core.errors import AppError
from heloyu.integrations.auth_provider import AuthProviderUnavailableError

KID = "test-kid"
PRIVATE = ec.generate_private_key(ec.SECP256R1())
SETTINGS = Settings(_env_file=None, auth_jwt_issuer="heloyu-auth-unit")


class FakeProvider:
    def __init__(self) -> None:
        self.calls = 0
        self.fail = False

    async def jwks(self) -> dict[str, Any]:
        self.calls += 1
        if self.fail:
            raise AuthProviderUnavailableError("down")
        public = jwt.algorithms.ECAlgorithm.to_jwk(PRIVATE.public_key(), as_dict=True)
        return {
            "keys": [
                public | {"kid": KID, "alg": "ES256"},
                {"kid": "hs", "alg": "HS256", "kty": "oct", "k": "eA"},
            ]
        }


def token(**overrides: Any) -> str:
    now = int(time.time())
    claims = {
        "sub": str(uuid.uuid4()),
        "session_id": str(uuid.uuid4()),
        "aud": "authenticated",
        "iss": "heloyu-auth-unit",
        "iat": now,
        "exp": now + 900,
        "role": "",
        "aal": "aal1",
    }
    headers = {"kid": overrides.pop("kid", KID)}
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, PRIVATE, algorithm="ES256", headers=headers)


@pytest.fixture(autouse=True)
def _clear() -> None:
    jwks_cache.clear()


async def test_valid_token() -> None:
    claims = await verify_access_token(token(aal="aal2", email="a@example.com"), SETTINGS, FakeProvider())  # type: ignore[arg-type]
    assert claims.aal == "aal2"
    assert claims.email == "a@example.com"


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"exp": int(time.time()) - 60}, "token_expired"),
        ({"aud": "someone-else"}, "invalid_token"),
        ({"iss": "elsewhere"}, "invalid_token"),
        ({"session_id": None}, "invalid_token"),
        ({"sub": "not-a-uuid"}, "invalid_token"),
        ({"role": "service_role"}, "invalid_token"),
        ({"is_anonymous": True}, "invalid_token"),
        ({"kid": "unknown"}, "invalid_token"),
    ],
)
async def test_invalid_tokens(overrides: dict[str, Any], code: str) -> None:
    with pytest.raises(AppError) as raised:
        await verify_access_token(token(**overrides), SETTINGS, FakeProvider())  # type: ignore[arg-type]
    assert raised.value.status_code == 401
    assert raised.value.code == code


@pytest.mark.parametrize(
    "bad",
    [
        "not-a-jwt",
        jwt.encode(
            {"sub": "x"}, "secret-key-for-hs256-tests-32bytes", algorithm="HS256", headers={"kid": KID}
        ),
        jwt.encode({"sub": "x"}, PRIVATE, algorithm="ES256"),  # no kid
    ],
)
async def test_wrong_algorithm_or_shape_is_refused(bad: str) -> None:
    with pytest.raises(AppError) as raised:
        await verify_access_token(bad, SETTINGS, FakeProvider())  # type: ignore[arg-type]
    assert raised.value.status_code == 401


async def test_auth_server_outage_while_fetching_keys_is_503() -> None:
    provider = FakeProvider()
    provider.fail = True
    with pytest.raises(AppError) as raised:
        await verify_access_token(token(), SETTINGS, provider)  # type: ignore[arg-type]
    assert raised.value.status_code == 503


async def test_keys_are_cached_and_unknown_kids_refetch_at_most_every_30_seconds() -> None:
    cache, provider = JwksCache(), FakeProvider()
    assert await cache.key(KID, provider) is not None  # type: ignore[arg-type]
    assert await cache.key(KID, provider) is not None  # type: ignore[arg-type]
    assert await cache.key("rotated", provider) is None  # type: ignore[arg-type]
    assert provider.calls == 1
    assert await cache.key("hs", provider) is None  # type: ignore[arg-type]  # symmetric keys are never used
