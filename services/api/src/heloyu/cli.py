"""Operator commands: `python -m heloyu.cli <command>`.

gen-auth-keys   Print fresh local GoTrue/API key settings as .env lines (development and test only).
"""

import base64
import json
import secrets
import sys
import uuid

from cryptography.hazmat.primitives.asymmetric import ec


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def auth_key_settings() -> dict[str, str]:
    """ES256 signing key for GoTrue, a verify-only service key for API admin calls, and passwords."""
    private = ec.generate_private_key(ec.SECP256R1())
    numbers = private.private_numbers()
    signing = {
        "kty": "EC",
        "crv": "P-256",
        "kid": str(uuid.uuid4()),
        "alg": "ES256",
        "use": "sig",
        "key_ops": ["sign", "verify"],
        "x": _b64(numbers.public_numbers.x.to_bytes(32, "big")),
        "y": _b64(numbers.public_numbers.y.to_bytes(32, "big")),
        "d": _b64(numbers.private_value.to_bytes(32, "big")),
    }
    service_key = _b64(secrets.token_bytes(32))
    service = {
        "kty": "oct",
        "kid": "heloyu-api-service",
        "alg": "HS256",
        "k": service_key,
        "key_ops": ["verify"],
    }
    return {
        "AUTH_JWT_KEYS": json.dumps([signing, service], separators=(",", ":")),
        "AUTH_SERVICE_KEY": service_key,
        # GoTrue requires a legacy HS256 secret; nobody else knows this one, so it can't mint tokens.
        "AUTH_LEGACY_JWT_SECRET": secrets.token_hex(32),
        "AUTH_DB_PASSWORD": secrets.token_urlsafe(24),
    }


def main(argv: list[str]) -> int:
    if argv[1:2] == ["gen-auth-keys"]:
        for name, value in auth_key_settings().items():
            print(f"{name}='{value}'")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
