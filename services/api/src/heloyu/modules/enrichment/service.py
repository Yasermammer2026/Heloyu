"""Optional AI profile help (MAT-12/13, AI-S02 to S10): consent, durable jobs, stale-result rejection.

Flow: a final answer or a consent change computes the allowlisted input and its hash in the request's
transaction; if the stored row is for another input, it becomes `pending` (durable). After the commit
the API enqueues a job; a beat sweep enqueues anything missed. A job takes a short lease (`working`),
calls the provider outside any transaction, then stores the result only if the row still names the same
input, consent still stands and the account still exists. Matching reads stored suggestions only and
never calls the provider.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from heloyu.core.config import Settings
from heloyu.core.errors import AppError
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts import service as accounts
from heloyu.modules.accounts.models import AccountStatus, ConsentKind, User
from heloyu.modules.audit.service import record
from heloyu.modules.enrichment.models import ProfileEnrichment
from heloyu.modules.enrichment.providers import (
    PROMPT_VERSION,
    InvalidOutputError,
    ProfileEnricher,
    ProviderUnavailableError,
)
from heloyu.modules.enrichment.schemas import AiProfileOut, State, Suggestions
from heloyu.modules.enrichment.scrub import EnrichmentInput, build_input
from heloyu.modules.enrichment.vocabulary import CATEGORIES, VERSION
from heloyu.modules.profiles.models import UserLanguage
from heloyu.modules.questions.models import ProfileAnswer
from heloyu.modules.questions.service import NOTICE, accepted, ready_for_matching
from heloyu.modules.switches.service import is_paused

logger = logging.getLogger(__name__)

SWITCH = "ai_profile"
BACKOFF = (timedelta(minutes=2), timedelta(minutes=15), timedelta(hours=2))


# --- consent ----------------------------------------------------------------------------------------
async def consented(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return await accepted(session, user_id)


async def forget(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Withdrawal: derived suggestions go at once; a job in flight finds no row and discards its result."""
    from sqlalchemy import delete

    from heloyu.modules.profiles.models import ProfilePage

    await session.execute(delete(ProfilePage).where(ProfilePage.user_id == user_id))
    row = await session.get(ProfileEnrichment, user_id, with_for_update=True)
    if row is not None:
        await session.delete(row)
    await session.flush()


async def set_consent(session: AsyncSession, user: User, enabled: bool) -> bool:
    """Required notice for introductions, independent of Spark. Returns whether a job should be enqueued."""
    await session.scalar(select(User.id).where(User.id == user.id).with_for_update())
    on = await consented(session, user.id)
    if enabled and not on:
        accounts.grant(session, user.id, ConsentKind.AI_PROFILE, "introductions", NOTICE)
    elif not enabled and on:
        await accounts.withdraw(session, user.id, ConsentKind.AI_PROFILE)
    if enabled != on:
        record(
            session,
            "consent.ai_profile_" + ("granted" if enabled else "revoked"),
            actor_type="user",
            actor_id=user.id,
            subject_type="user",
            subject_id=user.id,
        )
    await session.flush()
    if not enabled:
        await forget(session, user.id)
        return False
    return await refresh(session, user)


# --- inputs and durable pending state ---------------------------------------------------------------
async def current_input(session: AsyncSession, user_id: uuid.UUID) -> EnrichmentInput | None:
    """The allowlisted input, or None when there is nothing to send (all "Not sure yet")."""
    target = await session.scalar(
        select(UserLanguage).where(UserLanguage.user_id == user_id, UserLanguage.is_active)
    )
    if target is None:
        return None
    from heloyu.modules.languages.models import Language

    language = await session.get(Language, target.language_id)
    answers = {
        row.question: f"{row.prompt} — {row.body}" if row.prompt and row.body else row.body
        for row in await session.scalars(
            select(ProfileAnswer).where(ProfileAnswer.user_id == user_id, ProfileAnswer.state == "answered")
        )
    }
    data = build_input(language.code if language else "", target.level, answers)
    return data if data.answers else None


async def refresh(session: AsyncSession, user: User) -> bool:
    """Marks a job as needed when consent stands, the questions are done and the input changed.
    Returns True when the caller should enqueue after committing."""
    if not await consented(session, user.id) or not await ready_for_matching(session, user):
        return False
    data = await current_input(session, user.id)
    row = await session.get(ProfileEnrichment, user.id, with_for_update=True)
    if data is None:
        if row is not None:  # nothing left to derive from: keep only what was removed
            row.topics, row.communication, row.motivations, row.partner_preferences = [], [], [], []
            row.state, row.input_hash = "ready", "empty"
        return False
    digest = data.digest()
    if row is not None and row.input_hash == digest and row.vocabulary_version in (VERSION, None):
        return False  # the same input: nothing new to do (a lost job is picked up by the sweep)
    if row is None:
        row = ProfileEnrichment(user_id=user.id, input_hash=digest, removed=[])
        session.add(row)
    # Suggestions from the old answers no longer apply: until the new ones arrive, matching uses the answers.
    row.topics, row.communication, row.motivations, row.partner_preferences = [], [], [], []
    row.requested_at = utcnow()
    row.state, row.input_hash, row.attempts = "pending", digest, 0
    row.next_attempt_at, row.lease_until = None, None
    await session.flush()
    return True


# --- reading and corrections ------------------------------------------------------------------------
def effective(row: ProfileEnrichment | None) -> dict[str, list[str]]:
    """The suggestions matching may use: stored values minus what the person removed."""
    if row is None or row.state != "ready":
        return {category: [] for category in CATEGORIES}
    removed = set(row.removed)
    return {
        category: [value for value in getattr(row, category) if f"{category}:{value}" not in removed]
        for category in CATEGORIES
    }


async def ai_profile_out(session: AsyncSession, user: User, settings: Settings) -> AiProfileOut:
    consent = await consented(session, user.id)
    available = settings.ai_profile_provider != "off" and not await is_paused(session, SWITCH)
    row = await session.get(ProfileEnrichment, user.id)
    state: State
    if not consent:
        state = "off"
    elif not available:
        state = "unavailable"
    elif not await ready_for_matching(session, user):
        state = "waiting"
    elif row is None and await current_input(session, user.id) is None:
        state = "ready"
    elif row is None or row.state in ("pending", "working"):
        state = "working"
    elif row.state == "failed":
        state = "unavailable"
    else:
        state = "ready"
    removed: dict[str, list[str]] = {category: [] for category in CATEGORIES}
    for item in row.removed if row else []:
        category, _, value = item.partition(":")
        removed.setdefault(category, []).append(value)
    return AiProfileOut(
        consent=consent,
        available=available,
        state=state,
        suggestions=Suggestions(**effective(row if consent else None)),
        removed=Suggestions(**{category: removed[category] for category in CATEGORIES}),
    )


def _item(category: str, value: str) -> str:
    if value not in CATEGORIES.get(category, ()):
        raise AppError(404, "unknown_suggestion", "There is no such suggestion.")
    return f"{category}:{value}"


async def remove_item(session: AsyncSession, user: User, category: str, value: str) -> None:
    item = _item(category, value)
    row = await session.get(ProfileEnrichment, user.id, with_for_update=True)
    if row is None:
        raise AppError(404, "unknown_suggestion", "There is no such suggestion.")
    if item not in row.removed:
        row.removed = [*row.removed, item]
    await session.flush()


async def restore_item(session: AsyncSession, user: User, category: str, value: str) -> None:
    """Undo a removal."""
    item = _item(category, value)
    row = await session.get(ProfileEnrichment, user.id, with_for_update=True)
    if row is not None and item in row.removed:
        row.removed = [entry for entry in row.removed if entry != item]
    await session.flush()


# --- caps -------------------------------------------------------------------------------------------
async def _within_caps(
    redis: Redis,
    settings: Settings,
    user_id: uuid.UUID,
    *,
    purpose: str = "person",
    person_limit: int | None = None,
) -> bool:
    """Counts one call against the day's per-person and global caps. Fails closed: no Redis, no call."""
    day = datetime.now(UTC).strftime("%Y%m%d")
    bucket, limit = budget(purpose, settings)
    keys = (f"ai_profile:{bucket}:{day}", f"ai_profile:{purpose}:{day}:{user_id}")
    try:
        # Reserve both counters together so a refused attempt cannot exhaust another budget.
        return bool(
            await redis.eval(
                """
            for i,key in ipairs(KEYS) do
              if tonumber(redis.call('GET',key) or '0') >= tonumber(ARGV[i]) then return 0 end
            end
            for _,key in ipairs(KEYS) do
              redis.call('INCR',key)
              redis.call('EXPIRE',key,172800)
            end
            return 1
            """,
                2,
                *keys,
                limit,
                person_limit or settings.ai_profile_person_daily,
            )
        )
    except RedisError:
        logger.warning("ai_profile caps unavailable")
        return False


def budget(purpose: str, settings: Settings) -> tuple[str, int]:
    if purpose == "question":
        return "questions", settings.ai_questions_daily_calls
    if purpose in ("page", "rewrite", "translation"):
        return "pages", settings.ai_pages_daily_calls
    return "calls", settings.ai_profile_daily_calls


async def _tally(redis: Redis, status: str, result: Any) -> None:
    """Today's usage for the staff overview: tokens on success, a failed attempt otherwise. Counts only,
    never content; best effort (a Redis outage loses a count, nothing else)."""
    day = datetime.now(UTC).strftime("%Y%m%d")
    counts = (
        {
            f"ai_profile:tokens_in:{day}": result.input_tokens,
            f"ai_profile:tokens_out:{day}": result.output_tokens,
        }
        if status == "ok"
        else {f"ai_profile:errors:{day}": 1}
    )
    try:
        for key, amount in counts.items():
            await redis.incrby(key, int(amount))
            await redis.expire(key, 2 * 86400)
    except RedisError:
        logger.warning("ai_profile usage count unavailable")


# --- the job ----------------------------------------------------------------------------------------
async def _still_wanted(session: AsyncSession, user: User | None, row: ProfileEnrichment | None) -> bool:
    return (
        user is not None
        and row is not None
        and user.status == AccountStatus.ACTIVE
        and await consented(session, user.id)
    )


async def run(
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    enricher: ProfileEnricher | None,
    settings: Settings,
    user_id: uuid.UUID,
    now: datetime | None = None,
) -> str:
    """One enrichment attempt. Returns what happened (for logs and tests), never the content."""
    now = now or utcnow()
    async with sessions() as session:
        row = await session.get(ProfileEnrichment, user_id, with_for_update=True)
        user = await session.get(User, user_id)
        if (
            row is None
            or row.state == "ready"
            or (row.state == "failed" and (not row.next_attempt_at or row.next_attempt_at > now))
        ):
            return "skipped"
        if row.state == "working" and row.lease_until and row.lease_until > now:
            return "skipped"  # another job holds it
        if not await _still_wanted(session, user, row):
            return "skipped"
        if enricher is None or await is_paused(session, SWITCH):
            return "paused"  # stays pending; the sweep tries again once switched back on
        data = await current_input(session, user_id)
        if data is None or data.digest() != row.input_hash:
            return "stale"  # the answers changed; that change queued its own job
        if row.next_attempt_at and row.next_attempt_at > now:
            return "later"
        if not await _within_caps(redis, settings, user_id):
            row.next_attempt_at = now + timedelta(hours=1)
            await session.commit()
            return "capped"
        if row.state == "failed":
            row.attempts = 0
        row.state, row.attempts = "working", row.attempts + 1
        row.lease_until = now + timedelta(seconds=settings.ai_profile_timeout_seconds * 2 + 10)
        requested = row.requested_at
        digest, attempt = row.input_hash, row.attempts
        await session.commit()

    status: str
    result: Any = None
    try:
        result = await enricher.enrich(data)
        status = "ok"
    except ProviderUnavailableError:
        status = "unavailable"
    except InvalidOutputError:
        status = "invalid"
    await _tally(redis, status, result)

    async with sessions() as session:
        row = await session.get(ProfileEnrichment, user_id, with_for_update=True)
        user = await session.get(User, user_id)
        if (
            not await _still_wanted(session, user, row)
            or row is None
            or row.input_hash != digest
            or row.requested_at != requested
        ):
            await session.rollback()
            logger.info("ai_profile result discarded (stale) attempt=%s", attempt)
            return "discarded"
        if status == "ok":
            extraction = result.extraction
            row.topics = list(extraction.topics)
            row.communication = list(extraction.communication)
            row.motivations = list(extraction.motivations)
            row.partner_preferences = list(extraction.partner_preferences)
            row.state, row.completed_at, row.lease_until = "ready", utcnow(), None
            row.vocabulary_version, row.prompt_version, row.model = VERSION, PROMPT_VERSION, result.model
            logger.info(
                "ai_profile ok model=%s latency_ms=%s tokens_in=%s tokens_out=%s",
                result.model,
                result.latency_ms,
                result.input_tokens,
                result.output_tokens,
            )
        elif attempt >= settings.ai_profile_max_attempts:
            row.state, row.lease_until = "failed", None  # the structured answers are used instead
            row.next_attempt_at = now + timedelta(hours=settings.ai_profile_retry_hours)
            logger.warning("ai_profile deferred status=%s attempts=%s", status, attempt)
        else:
            row.state, row.lease_until = "pending", None
            row.next_attempt_at = utcnow() + BACKOFF[min(attempt - 1, len(BACKOFF) - 1)]
            logger.info("ai_profile retry later status=%s attempt=%s", status, attempt)
        await session.commit()
    return status


async def due(session: AsyncSession, now: datetime | None = None) -> list[uuid.UUID]:
    """Jobs the sweep should (re)enqueue: pending and due, or working with an expired lease."""
    now = now or utcnow()
    rows = await session.scalars(
        select(ProfileEnrichment.user_id)
        .where(
            or_(
                (ProfileEnrichment.state.in_(("pending", "failed")))
                & or_(ProfileEnrichment.next_attempt_at.is_(None), ProfileEnrichment.next_attempt_at <= now),
                (ProfileEnrichment.state == "working") & (ProfileEnrichment.lease_until <= now),
            )
        )
        .limit(500)
    )
    return list(rows)
