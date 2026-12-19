"""Redis fixed-window rate limits. Keys hold only hashes of identifiers (never raw e-mails or IPs)."""

import hashlib
from dataclasses import dataclass

from redis.asyncio import Redis

from heloyu.core.errors import AppError


@dataclass(frozen=True)
class Limit:
    name: str
    limit: int
    window_seconds: int


def _key(limit: Limit, identity: str) -> str:
    digest = hashlib.sha256(identity.strip().lower().encode()).hexdigest()[:32]
    return f"ratelimit:{limit.name}:{digest}"


async def hit(redis: Redis, limit: Limit, identity: str) -> int:
    """Count one attempt; returns the seconds to wait if the limit is now exceeded, else 0."""
    key = _key(limit, identity)
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, limit.window_seconds, nx=True)
        pipe.ttl(key)
        count, _, ttl = await pipe.execute()
    if int(count) > limit.limit:
        return max(int(ttl), 1)
    return 0


async def enforce(redis: Redis, limit: Limit, *identities: str) -> None:
    """Count the attempt against every identity (e.g. e-mail and IP); refuse if any is over its limit."""
    waits = [await hit(redis, limit, identity) for identity in identities if identity]
    wait = max(waits, default=0)
    if wait:
        raise AppError(
            429,
            "rate_limited",
            "Too many attempts. Try again later.",
            headers={"Retry-After": str(wait)},
        )


async def reset(redis: Redis, limit: Limit, identity: str) -> None:
    await redis.delete(_key(limit, identity))
