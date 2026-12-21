"""Operator commands: `python -m heloyu.cli <command>`.

gen-auth-keys   Print fresh local GoTrue/API key settings as .env lines (development and test only).
add-university  --name N --short-name S --country CC --domain D [--domain D2] [--city C]
                Add a university that offers Campus Connect (until the staff screens in 3.8).
add-invite      --domain D [--slug S] [--label L] [--days N]
                Make an invite link for the university that issues domain D; prints heloyu://invite/<slug>.
create-staff    --email E --name N --role support|moderator|operations|administrator [--language en|ar]
                Create a staff account (the first administrator; later ones from the admin). The member gets
                a code by e-mail to choose their password and sets up TOTP at first sign-in.
"""

import argparse
import asyncio
import base64
import json
import secrets
import sys
import uuid
from collections.abc import Awaitable, Callable

from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy.ext.asyncio import AsyncSession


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


async def _with_session(action: "Callable[[AsyncSession], Awaitable[str]]") -> str:
    from heloyu.infrastructure.db import get_sessionmaker

    async with get_sessionmaker()() as session:
        return await action(session)


def _campus_command(command: str, args: list[str]) -> str:
    from heloyu.modules.universities import ops, service

    parser = argparse.ArgumentParser(prog=f"heloyu.cli {command}")
    if command == "add-university":
        parser.add_argument("--name", required=True)
        parser.add_argument("--short-name", required=True)
        parser.add_argument("--country", required=True)
        parser.add_argument("--city")
        parser.add_argument("--domain", action="append", required=True)
    else:
        parser.add_argument("--domain", required=True)
        parser.add_argument("--slug")
        parser.add_argument("--label")
        parser.add_argument("--days", type=int)
    options = parser.parse_args(args)

    async def run(session: AsyncSession) -> str:
        if command == "add-university":
            university = await ops.add_university(
                session,
                name=options.name,
                short_name=options.short_name,
                country=options.country,
                city=options.city,
                domains=options.domain,
            )
            return f"university {university.id}"
        issuer = await service.university_for_domain(session, options.domain.lower())
        if issuer is None:
            raise SystemExit(f"No active university issues {options.domain}")
        invite = await ops.add_invite(
            session, issuer, slug=options.slug, label=options.label, days=options.days
        )
        return f"heloyu://invite/{invite.slug}"

    return asyncio.run(_with_session(run))


def _create_staff(args: list[str]) -> str:
    from heloyu.core.config import get_settings
    from heloyu.infrastructure.email import OutgoingEmail, deliver, sender_for
    from heloyu.integrations.auth_provider import get_auth_provider
    from heloyu.modules.staff.models import StaffRole
    from heloyu.modules.staff.schemas import StaffCreateIn
    from heloyu.modules.staff.service import create_staff

    parser = argparse.ArgumentParser(prog="heloyu.cli create-staff")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", required=True, choices=[role.value for role in StaffRole])
    parser.add_argument("--language", default="en", choices=["en", "ar"])
    options = parser.parse_args(args)
    data = StaffCreateIn(
        email=options.email,
        display_name=options.name,
        role=StaffRole(options.role),
        language=options.language,
    )
    outbox: list[OutgoingEmail] = []

    async def run(session: AsyncSession) -> str:
        provider = get_auth_provider()
        try:
            member = await create_staff(session, provider, outbox.append, data, actor=None)
        finally:
            await provider.aclose()
        sender = sender_for(get_settings())
        for message in outbox:
            await deliver(sender, message)
        return f"Staff member {member.id} ({member.role}) created; a password code was e-mailed to them."

    return asyncio.run(_with_session(run))


def main(argv: list[str]) -> int:
    if argv[1:2] == ["gen-auth-keys"]:
        for name, value in auth_key_settings().items():
            print(f"{name}='{value}'")
        return 0
    if argv[1:2] in (["add-university"], ["add-invite"]):
        print(_campus_command(argv[1], argv[2:]))
        return 0
    if argv[1:2] == ["create-staff"]:
        print(_create_staff(argv[2:]))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
