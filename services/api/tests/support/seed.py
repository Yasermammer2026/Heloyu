"""Deterministic test data helpers.

Modules register seeders here; `make test-db-reset` applies them after migrating, so end-to-end suites
start from the same data. Every seeder must be deterministic and use fictional data only (reserved
`.example` domains, invented names).
"""

import random
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

SEED = 20261218
FIXED_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
_NAMESPACE = uuid.UUID("6f1c2d8e-4a5b-4c3d-9e8f-0a1b2c3d4e5f")

Seeder = Callable[[AsyncSession], Awaitable[None]]
SEEDERS: list[Seeder] = []


def stable_uuid(name: str) -> uuid.UUID:
    """The same name always yields the same UUID, e.g. stable_uuid("user:alice")."""
    return uuid.uuid5(_NAMESPACE, name)


def seeded_random(seed: int = SEED) -> random.Random:
    return random.Random(seed)  # noqa: S311 - test data, not cryptography


async def apply_seeders(session: AsyncSession) -> None:
    for seeder in SEEDERS:
        await seeder(session)


# --- Campus Connect: a fictional university for the end-to-end flows (V3 p. 8 uses "Kestrel"). ---
TEST_UNIVERSITY_DOMAIN = "kestrel.example"
TEST_INVITE_SLUG = "kestrel-week"


async def seed_campus(session: AsyncSession) -> None:
    from heloyu.modules.universities import ops

    university = await ops.add_university(
        session,
        name="Kestrel University",
        short_name="Kestrel",
        city="Dublin",
        country="IE",
        domains=[TEST_UNIVERSITY_DOMAIN],
    )
    await ops.add_invite(session, university, slug=TEST_INVITE_SLUG, label="End-to-end tests")


SEEDERS.append(seed_campus)
