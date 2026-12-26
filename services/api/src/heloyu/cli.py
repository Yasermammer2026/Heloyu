"""Operator commands: `python -m heloyu.cli <command>`.

gen-auth-keys   Print fresh local GoTrue/API key settings as .env lines (development and test only).
add-university  --name N --short-name S --country CC --domain D [--domain D2] [--city C]
                Add a university that offers Campus Connect (until the staff screens in 3.8).
add-invite      --domain D [--slug S] [--label L] [--days N]
                Make an invite link for the university that issues domain D; prints heloyu://invite/<slug>.
create-staff    --email E --name N --role support|moderator|operations|administrator [--language en|ar]
                Create a staff account (the first administrator; later ones from the admin). The member gets
                a code by e-mail to choose their password and sets up TOTP at first sign-in.
test-people     --email E
                Local development only: add about twelve fictional people who can meet only account E
                (brief 4.8). Running it again adds nobody twice.
test-people-remove [--yes]
                Local development only: show what would be removed, then (after "yes") remove the test
                people and the introductions and rooms that exist only because of them.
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


def _test_people(command: str, args: list[str]) -> str:
    from redis.asyncio import Redis

    from heloyu.core.config import get_settings
    from heloyu.integrations.auth_provider import GoTrueClient
    from heloyu.modules.accounts.models import User
    from heloyu.modules.test_people import service

    settings = get_settings()
    service.refuse_unless_local_development(settings)
    parser = argparse.ArgumentParser(prog=f"heloyu.cli {command}")
    if command == "test-people":
        parser.add_argument("--email", required=True)
    else:
        parser.add_argument("--yes", action="store_true", help="remove without asking")
    options = parser.parse_args(args)

    async def run(session: AsyncSession) -> str:
        from sqlalchemy import select

        redis = Redis.from_url(str(settings.redis_url))
        try:
            if command == "test-people":
                provider = GoTrueClient(settings)
                try:
                    found = await provider.find_user_by_email(options.email)
                finally:
                    await provider.aclose()
                owner = (
                    await session.scalar(select(User).where(User.auth_subject == uuid.UUID(found.id)))
                    if found
                    else None
                )
                if owner is None:
                    raise service.RefusedError("No local account signs in with that e-mail address.")
                added = await service.add(session, redis, owner)
                await session.commit()
                if not added:
                    return "Nothing to add: this account already has its test people."
                return f"Added {len(added)} test people: " + ", ".join(added) + ". They start matching now."
            removal = await service.plan_removal(session)
            if not removal.people:
                return "There are no test people to remove."
            print(removal.describe())
            answer = (
                "yes" if options.yes else await asyncio.to_thread(input, "Remove all of this? Type yes: ")
            )
            if answer.strip().lower() != "yes":
                return "Nothing removed."
            await service.remove(session, redis, removal)
            await session.commit()
            return "Removed."
        finally:
            await redis.aclose()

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
    if argv[1:2] in (["test-people"], ["test-people-remove"]):
        from heloyu.modules.test_people.service import RefusedError

        try:
            print(_test_people(argv[1], argv[2:]))
        except RefusedError as refused:
            print(refused, file=sys.stderr)
            return 1
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
