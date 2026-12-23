"""Ranked candidate ids and scores per person, in Redis, briefly (MAT-14).

Only ids and scores are cached, never profiles. Keys carry the rules version; values carry a digest of
the person's own matching inputs, so a changed preference misses the cache. Candidates' changes are
caught by the short TTL and by the PostgreSQL recheck before every offer, acceptance and room. Blocks,
pauses and new relationships call `forget`. If Redis fails, the caller computes directly.
"""

import dataclasses
import hashlib
import json
import logging
import uuid

from redis.asyncio import Redis
from redis.exceptions import RedisError

from heloyu.modules.enrichment.vocabulary import VERSION as VOCABULARY_VERSION
from heloyu.modules.matching.engine.person import Person
from heloyu.modules.matching.engine.rank import Ranked
from heloyu.modules.matching.engine.rules import VERSION as RULES_VERSION

logger = logging.getLogger(__name__)

TTL_SECONDS = 120
FORMATS = ("partner", "circle")
POOLS = ("all", "waiting")  # everyone who could fit, or only people waiting to be introduced


def key(user_id: uuid.UUID, format: str, pool: str = "all") -> str:
    return f"match:{RULES_VERSION}:v{VOCABULARY_VERSION}:{format}:{pool}:{user_id}"


def inputs_digest(person: Person) -> str:
    """The person's own inputs, without waiting time (which changes every second and is only a bonus)."""
    fields = dataclasses.asdict(dataclasses.replace(person, waiting_since=None))
    canonical = json.dumps(
        fields,
        sort_keys=True,
        default=lambda value: sorted(map(str, value)) if isinstance(value, (set, frozenset)) else str(value),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


async def read(redis: Redis, person: Person, format: str, pool: str = "all") -> list[Ranked] | None:
    try:
        raw = await redis.get(key(person.id, format, pool))
    except RedisError:
        logger.warning("matching cache unavailable; computing directly")
        return None
    if raw is None:
        return None
    try:
        stored = json.loads(raw)
        if stored["inputs"] != inputs_digest(person):
            return None
        return [Ranked(uuid.UUID(item[0]), float(item[1]), int(item[2])) for item in stored["ranked"]]
    except (ValueError, KeyError, TypeError, IndexError):
        return None  # anything unexpected is a miss, never an error


async def write(redis: Redis, person: Person, format: str, ranked: list[Ranked], pool: str = "all") -> None:
    value = json.dumps(
        {
            "inputs": inputs_digest(person),
            "ranked": [[str(item.id), item.score, item.waited_seconds] for item in ranked],
        }
    )
    try:
        await redis.set(key(person.id, format, pool), value, ex=TTL_SECONDS)
    except RedisError:
        logger.warning("matching cache unavailable; result not cached")


async def forget(redis: Redis, *user_ids: uuid.UUID) -> None:
    """Drops cached rankings of these people (after a block, a pause, a new partnership...)."""
    keys = [key(user_id, format, pool) for user_id in user_ids for format in FORMATS for pool in POOLS]
    if not keys:
        return
    try:
        await redis.delete(*keys)
    except RedisError:
        logger.warning("matching cache unavailable; entries expire on their own")
