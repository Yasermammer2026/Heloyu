"""Deterministic test data helpers.

There are no business tables yet. Modules register seeders here as they arrive; every seeder must be
deterministic (fixed ids, fixed clock, seeded randomness) so runs are reproducible.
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
