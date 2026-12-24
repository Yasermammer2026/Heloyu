"""Optional AI help with the matching profile (Phase 4.2, MAT-12/13, AI-S02 to S10) on the real test
services. The provider is the deterministic fake or a test double (a true external); the job runs in
process, exactly as the Celery task runs it.

Acceptance (docs/phase-4-status.md, 4.2 criteria): off by default and separate from Spark; nothing is
sent before the person opts in and finishes the questions; one job per input; a result for an older
input, a withdrawn consent or a gone account is discarded; withdrawing deletes the suggestions; outages
and bad output are retried a bounded number of times and then fall back to the answers; caps, the
setting and the pause switch stop calls; a removed suggestion stays removed; answers never reach logs.
"""

import io
import json
import logging
import uuid
import zipfile
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import case, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from heloyu.core.config import Settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import ConsentKind, ConsentRecord
from heloyu.modules.enrichment import jobs
from heloyu.modules.enrichment import service as enrichment
from heloyu.modules.enrichment.models import ProfileEnrichment
from heloyu.modules.enrichment.providers import FakeEnricher, Outcome
from heloyu.modules.enrichment.scrub import EnrichmentInput
from heloyu.modules.switches.models import FeatureSwitch
from tests.integration.test_questions import ANSWERS, answer_all, answers_of, put, read
from tests.support.accounts import bearer
from tests.support.onboarding import onboarded
from tests.support.privacy import sweep

pytestmark = [pytest.mark.integration, pytest.mark.covers("enrichment", "questions", "privacy")]

MARKER = "zq-ai-marker-51c2"


@pytest.fixture
def queued(monkeypatch: pytest.MonkeyPatch) -> list[uuid.UUID]:
    """Records enqueues instead of reaching the broker; the test runs the job itself."""
    calls: list[uuid.UUID] = []
    monkeypatch.setattr(jobs, "enqueue", calls.append)
    return calls


@pytest.fixture
def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
async def redis(test_settings: Settings) -> Any:
    client = Redis.from_url(str(test_settings.redis_url))
    yield client
    await client.aclose()


@pytest.fixture
def roomy(test_settings: Settings) -> Settings:
    """High caps, so the shared daily counter never decides a test that is not about caps."""
    return test_settings.model_copy(update={"ai_profile_person_daily": 50, "ai_profile_daily_calls": 10**6})


class Counting:
    """A provider double that counts calls and can act while "the provider is thinking"."""

    name = "counting"

    def __init__(self, during: Any = None, inner: Any = None) -> None:
        self.calls: list[EnrichmentInput] = []
        self.during = during
        self.inner = inner or FakeEnricher()

    async def enrich(self, data: EnrichmentInput) -> Outcome:
        self.calls.append(data)
        if self.during:
            await self.during()
        outcome: Outcome = await self.inner.enrich(data)
        return outcome


def uid(session: dict[str, Any]) -> uuid.UUID:
    return uuid.UUID(session["account"]["id"])


async def consent(api: AsyncClient, session: dict[str, Any], enabled: bool = True) -> dict[str, Any]:
    response = await api.put(
        "/v1/me/ai-profile/notice",
        json={"version": "introductions-1", "enabled": enabled},
        headers=bearer(session),
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


async def ai(api: AsyncClient, session: dict[str, Any]) -> dict[str, Any]:
    response = await api.get("/v1/me/ai-profile", headers=bearer(session))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


async def row_of(engine: AsyncEngine, user_id: uuid.UUID) -> ProfileEnrichment | None:
    async with AsyncSession(engine) as db:
        return await db.get(ProfileEnrichment, user_id)


async def ready_person(api: AsyncClient, queued: list[uuid.UUID]) -> dict[str, Any]:
    session = await onboarded(api)
    await answer_all(api, session)
    await consent(api, session)
    assert queued == [uid(session)]
    return session


# --- consent and when anything is sent ---------------------------------------------------------------
async def test_off_by_default_and_answering_sends_nothing(
    api: AsyncClient, engine: AsyncEngine, queued: list[uuid.UUID]
) -> None:
    session = await onboarded(api)
    await answer_all(api, session)
    body = await ai(api, session)
    assert body["consent"] is False
    assert body["state"] == "off"
    assert body["available"] is True
    assert body["suggestions"] == {key: [] for key in body["suggestions"]}
    assert queued == []
    assert await row_of(engine, uid(session)) is None


async def test_consent_is_separate_from_spark_and_waits_for_the_questions(
    api: AsyncClient, engine: AsyncEngine, queued: list[uuid.UUID]
) -> None:
    session = await onboarded(api)
    body = await consent(api, session)
    assert body["consent"] is True
    assert body["state"] == "waiting"
    assert queued == []  # nothing to send yet
    async with AsyncSession(engine) as db:
        kinds = set(await db.scalars(select(ConsentRecord.kind).where(ConsentRecord.user_id == uid(session))))
    assert ConsentKind.AI_PROFILE in kinds
    assert ConsentKind.AI_ASSIST not in kinds  # Spark stays its own choice
    await answer_all(api, session, skip="partner_qualities")
    assert queued == []
    await put(api, session, "partner_qualities", ANSWERS["partner_qualities"])
    assert queued == [uid(session)]  # the final answer, after commit
    assert (await ai(api, session))["state"] == "working"
    row = await row_of(engine, uid(session))
    assert row is not None
    assert row.state == "pending"  # durable before the enqueue, so a lost message is swept up


async def test_a_job_stores_suggestions_from_the_answers_only(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    provider = Counting()
    assert await enrichment.run(sessions, redis, provider, roomy, uid(session)) == "ok"
    (sent,) = provider.calls
    assert set(sent.answers) == {"about_you", "enjoy_talking"}  # "Not sure yet" and choices never sent
    assert sent.language == "ar"
    body = await ai(api, session)
    assert body["state"] == "ready"
    assert body["suggestions"]["topics"] == ["food", "films", "family_life", "hometowns"]
    assert body["suggestions"]["communication"] == ["listener"]


async def test_one_job_per_input(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    provider = Counting()
    assert await enrichment.run(sessions, redis, provider, roomy, uid(session)) == "ok"
    assert await enrichment.run(sessions, redis, provider, roomy, uid(session)) == "skipped"  # a duplicate
    # Saving the same answer again, or switching consent on twice, queues nothing new.
    current = answers_of(await read(api, session))["about_you"]["revision"]
    await put(api, session, "about_you", ANSWERS["about_you"], revision=current)
    await consent(api, session)
    assert queued == [uid(session)]
    assert len(provider.calls) == 1
    # A changed answer is a new input: one new job.
    await put(api, session, "about_you", {"state": "answered", "text": "I love music"}, revision=current + 1)
    assert queued == [uid(session), uid(session)]
    assert await enrichment.run(sessions, redis, provider, roomy, uid(session)) == "ok"
    assert (await ai(api, session))["suggestions"]["topics"] == [
        "food",
        "music",
        "films",
        "family_life",
        "hometowns",
    ]


async def test_a_draft_never_starts_a_job(api: AsyncClient, queued: list[uuid.UUID]) -> None:
    session = await ready_person(api, queued)
    revision = answers_of(await read(api, session))["about_you"]["revision"]
    await put(api, session, "about_you", {"state": "draft", "text": "half a thou"}, revision=revision)
    assert queued == [uid(session)]


# --- stale results ---------------------------------------------------------------------------------
async def test_a_result_for_answers_that_changed_meanwhile_is_discarded(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    revision = answers_of(await read(api, session))["enjoy_talking"]["revision"]

    async def change() -> None:
        await put(api, session, "enjoy_talking", {"state": "answered", "text": "Football"}, revision=revision)

    assert await enrichment.run(sessions, redis, Counting(during=change), roomy, uid(session)) == "discarded"
    row = await row_of(engine, uid(session))
    assert row is not None
    assert row.state == "pending"
    assert row.topics == []  # the old answers' suggestions were never stored
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session)) == "ok"
    assert (await ai(api, session))["suggestions"]["topics"] == ["football"]


async def test_withdrawing_during_a_call_discards_the_result_and_deletes_everything(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)

    async def withdraw() -> None:
        await consent(api, session, enabled=False)

    assert (
        await enrichment.run(sessions, redis, Counting(during=withdraw), roomy, uid(session)) == "discarded"
    )
    assert await row_of(engine, uid(session)) is None
    body = await ai(api, session)
    assert body["state"] == "off"
    assert body["consent"] is False


async def test_withdrawing_from_privacy_settings_deletes_the_suggestions(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session)) == "ok"
    revoked = await api.post("/v1/me/consents/ai_profile/revoke", headers=bearer(session))
    assert revoked.status_code == 200, revoked.text
    assert await row_of(engine, uid(session)) is None
    assert (await ai(api, session))["state"] == "off"
    # Opting in again starts from the answers, fresh.
    await consent(api, session)
    assert queued == [uid(session), uid(session)]


async def stamped_later(engine: AsyncEngine, user_id: uuid.UUID, kind: str) -> None:
    """As if every consent so far had been stamped while the clock read 5 s later (WSL2 steps it back)."""
    async with AsyncSession(engine) as db:
        await db.execute(
            update(ConsentRecord)
            .where(ConsentRecord.user_id == user_id, ConsentRecord.kind == kind)
            .values(
                granted_at=func.now() + timedelta(seconds=5),
                revoked_at=case(
                    (ConsentRecord.revoked_at.is_(None), None), else_=func.now() + timedelta(seconds=6)
                ),
            )
        )
        await db.commit()


async def test_opting_in_again_after_the_clock_stepped_back_turns_it_on(
    api: AsyncClient, engine: AsyncEngine, queued: list[uuid.UUID]
) -> None:
    """Regression (flaky `test_withdrawing_from_privacy_settings_deletes_the_suggestions`): a new consent
    stamped a moment "before" the one just withdrawn still counts. Whether it is on never depends on the
    order of the clock readings."""
    session = await ready_person(api, queued)
    revoked = await api.post("/v1/me/consents/ai_profile/revoke", headers=bearer(session))
    assert revoked.status_code == 200, revoked.text
    await stamped_later(engine, uid(session), "ai_profile")
    body = await consent(api, session)
    assert body["consent"] is True
    assert body["state"] != "off"
    assert queued == [uid(session), uid(session)]
    off = await consent(api, session, enabled=False)  # and withdrawing it works the same way
    assert off["consent"] is False


async def test_a_job_for_a_gone_or_deleting_account_does_nothing(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    test_settings: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    assert (
        await api.post("/v1/me/deletion", json={"confirm": True}, headers=bearer(session))
    ).status_code == 202
    provider = Counting()
    assert await enrichment.run(sessions, redis, provider, roomy, uid(session)) == "skipped"
    assert provider.calls == []
    later = utcnow() + timedelta(days=test_settings.deletion_grace_days, minutes=1)
    assert (await sweep(engine, test_settings, now=later))["deletions_completed"] >= 1
    assert await row_of(engine, uid(session)) is None
    assert await enrichment.run(sessions, redis, provider, roomy, uid(session)) == "skipped"


# --- failures, retries and fallbacks ----------------------------------------------------------------
async def test_an_outage_is_retried_a_few_times_then_the_answers_are_used(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await onboarded(api)
    await answer_all(api, session)
    revision = answers_of(await read(api, session))["about_you"]["revision"]
    await put(
        api, session, "about_you", {"state": "answered", "text": "food [fake:unavailable]"}, revision=revision
    )
    await consent(api, session)
    now = utcnow()
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session), now=now) == "unavailable"
    row = await row_of(engine, uid(session))
    assert row is not None
    assert (row.state, row.attempts) == ("pending", 1)
    assert row.next_attempt_at is not None
    assert row.next_attempt_at > now
    assert (
        await enrichment.run(sessions, redis, Counting(), roomy, uid(session), now=now) == "later"
    )  # backoff
    async with AsyncSession(engine) as db:
        assert uid(session) not in await enrichment.due(db, now=now)
        assert uid(session) in await enrichment.due(db, now=now + timedelta(hours=3))
    for _ in range(roomy.ai_profile_max_attempts - 1):
        now += timedelta(hours=3)
        assert (
            await enrichment.run(sessions, redis, Counting(), roomy, uid(session), now=now) == "unavailable"
        )
    row = await row_of(engine, uid(session))
    assert row is not None
    assert (row.state, row.attempts) == ("failed", roomy.ai_profile_max_attempts)
    assert row.next_attempt_at == now + timedelta(hours=roomy.ai_profile_retry_hours)
    async with AsyncSession(engine) as db:
        assert uid(session) not in await enrichment.due(db, now)
        assert uid(session) in await enrichment.due(db, row.next_attempt_at)
    body = await ai(api, session)
    assert body["state"] == "unavailable"
    assert body["suggestions"]["topics"] == []
    assert (await read(api, session))["ready_for_matching"] is True  # the answers still work


@pytest.mark.parametrize("switch", ["[fake:invalid]", "[fake:sensitive]"])
async def test_output_outside_the_lists_is_never_stored(
    switch: str,
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await onboarded(api)
    await answer_all(api, session)
    revision = answers_of(await read(api, session))["about_you"]["revision"]
    await put(api, session, "about_you", {"state": "answered", "text": f"food {switch}"}, revision=revision)
    await consent(api, session)
    one = roomy.model_copy(update={"ai_profile_max_attempts": 1})
    assert await enrichment.run(sessions, redis, Counting(), one, uid(session)) == "invalid"
    row = await row_of(engine, uid(session))
    assert row is not None
    assert row.state == "failed"
    assert (row.topics, row.communication, row.motivations, row.partner_preferences) == ([], [], [], [])


async def test_a_worker_that_died_mid_call_is_picked_up_after_its_lease(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    now = utcnow()
    async with AsyncSession(engine) as db:
        row = await db.get(ProfileEnrichment, uid(session))
        assert row is not None
        row.state, row.lease_until = "working", now + timedelta(minutes=1)
        await db.commit()
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session), now=now) == "skipped"
    async with AsyncSession(engine) as db:
        assert uid(session) not in await enrichment.due(db, now=now)
        assert uid(session) in await enrichment.due(db, now=now + timedelta(minutes=2))
    later = now + timedelta(minutes=2)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session), now=later) == "ok"


# --- caps, the setting and the pause switch -------------------------------------------------------
async def today(redis: Redis, name: str) -> int:
    value = await redis.get(f"ai_profile:{name}:{datetime.now(UTC).strftime('%Y%m%d')}")
    return int(value or 0)


async def test_usage_is_counted_for_staff_tokens_on_success_and_failures_otherwise(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    before = {name: await today(redis, name) for name in ("tokens_in", "tokens_out", "errors")}
    session = await ready_person(api, queued)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session)) == "ok"
    assert await today(redis, "tokens_in") > before["tokens_in"]
    assert await today(redis, "tokens_out") == before["tokens_out"] + 40  # the fake's output tokens
    assert await today(redis, "errors") == before["errors"]

    failing = await onboarded(api)
    await answer_all(api, failing)
    revision = answers_of(await read(api, failing))["about_you"]["revision"]
    await put(
        api, failing, "about_you", {"state": "answered", "text": "food [fake:unavailable]"}, revision=revision
    )
    await consent(api, failing)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(failing)) == "unavailable"
    assert await today(redis, "errors") == before["errors"] + 1


async def test_the_per_person_daily_cap_stops_calls(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    capped = roomy.model_copy(update={"ai_profile_person_daily": 1})
    provider = Counting()
    assert await enrichment.run(sessions, redis, provider, capped, uid(session)) == "ok"
    revision = answers_of(await read(api, session))["about_you"]["revision"]
    await put(api, session, "about_you", {"state": "answered", "text": "Books"}, revision=revision)
    assert await enrichment.run(sessions, redis, provider, capped, uid(session)) == "capped"
    assert len(provider.calls) == 1
    assert (await ai(api, session))["state"] == "working"  # waits for tomorrow; nothing is lost


async def test_the_daily_cap_for_everyone_stops_calls(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    first = await ready_person(api, queued)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(first)) == "ok"  # the count is >= 1
    second = await onboarded(api)
    await answer_all(api, second)
    await consent(api, second)
    provider = Counting()
    full = roomy.model_copy(update={"ai_profile_daily_calls": 1})
    assert await enrichment.run(sessions, redis, provider, full, uid(second)) == "capped"
    assert provider.calls == []


async def test_without_redis_the_caps_fail_closed(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    roomy: Settings,
    free_port: int,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    down = Redis.from_url(f"redis://127.0.0.1:{free_port}/0", socket_connect_timeout=1)
    provider = Counting()
    try:
        assert await enrichment.run(sessions, down, provider, roomy, uid(session)) == "capped"
    finally:
        await down.aclose()
    assert provider.calls == []


async def test_switched_off_or_paused_means_no_calls_and_the_answers_still_work(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    # The setting (AI_PROFILE_PROVIDER=off) means there is no provider at all.
    assert await enrichment.run(sessions, redis, None, roomy, uid(session)) == "paused"
    provider = Counting()
    async with AsyncSession(engine) as db:
        db.add(FeatureSwitch(name="ai_profile", paused=True))
        await db.commit()
    try:
        assert await enrichment.run(sessions, redis, provider, roomy, uid(session)) == "paused"
        assert provider.calls == []
        body = await ai(api, session)
        assert (body["available"], body["state"]) == (False, "unavailable")
        assert (await read(api, session))["ready_for_matching"] is True
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(delete(FeatureSwitch).where(FeatureSwitch.name == "ai_profile"))
            await db.commit()
    assert await enrichment.run(sessions, redis, provider, roomy, uid(session)) == "ok"  # resumes


# --- corrections ---------------------------------------------------------------------------------
async def test_a_removed_suggestion_stays_removed_after_new_suggestions(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session)) == "ok"
    removed = await api.delete("/v1/me/ai-profile/suggestions/topics/films", headers=bearer(session))
    assert removed.status_code == 204
    again = await api.delete("/v1/me/ai-profile/suggestions/topics/films", headers=bearer(session))
    assert again.status_code == 204  # idempotent
    body = await ai(api, session)
    assert "films" not in body["suggestions"]["topics"]
    assert body["removed"]["topics"] == ["films"]
    revision = answers_of(await read(api, session))["about_you"]["revision"]
    await put(
        api, session, "about_you", {"state": "answered", "text": "More films, please"}, revision=revision
    )
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session)) == "ok"
    assert "films" not in (await ai(api, session))["suggestions"]["topics"]
    restored = await api.put("/v1/me/ai-profile/suggestions/topics/films", headers=bearer(session))
    assert restored.status_code == 204
    assert "films" in (await ai(api, session))["suggestions"]["topics"]


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("topics/weather_control", 404),
        ("politics/films", 422),
        ("topics/FILMS", 422),
        ("topics/x", 422),
    ],
)
async def test_unknown_suggestions_are_refused(
    path: str, status: int, api: AsyncClient, queued: list[uuid.UUID]
) -> None:
    session = await ready_person(api, queued)
    response = await api.delete(f"/v1/me/ai-profile/suggestions/{path}", headers=bearer(session))
    assert response.status_code == status, response.text


async def test_removing_before_any_suggestions_exist_is_not_found(api: AsyncClient) -> None:
    session = await onboarded(api)
    response = await api.delete("/v1/me/ai-profile/suggestions/topics/food", headers=bearer(session))
    assert response.status_code == 404


# --- permissions and privacy ---------------------------------------------------------------------
async def test_signed_out_people_cannot_read_or_change_anything(api: AsyncClient) -> None:
    assert (await api.get("/v1/me/ai-profile")).status_code == 401
    assert (
        await api.put("/v1/me/ai-profile/notice", json={"version": "introductions-1", "enabled": True})
    ).status_code == 401
    assert (await api.delete("/v1/me/ai-profile/suggestions/topics/food")).status_code == 401


async def test_the_consent_body_is_strict(api: AsyncClient) -> None:
    session = await onboarded(api)
    for body in ({}, {"enabled": "maybe"}, {"enabled": True, "extra": 1}):
        response = await api.put("/v1/me/ai-profile/notice", json=body, headers=bearer(session))
        assert response.status_code == 422, body


async def test_suggestions_are_private_to_their_owner(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    owner = await ready_person(api, queued)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(owner)) == "ok"
    other = await onboarded(api)
    body = await ai(api, other)
    assert body["suggestions"]["topics"] == []
    assert body["consent"] is False


async def test_suggestions_are_exported_and_deleted_with_the_account(
    api: AsyncClient,
    engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    test_settings: Settings,
    queued: list[uuid.UUID],
) -> None:
    session = await ready_person(api, queued)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session)) == "ok"
    assert (await api.post("/v1/me/export", headers=bearer(session))).status_code == 202
    path = (await api.post("/v1/me/export/link", headers=bearer(session))).json()["path"]
    with zipfile.ZipFile(io.BytesIO((await api.get(path)).content)) as archive:
        data = json.loads(archive.read("heloyu-data.json"))
    (exported,) = data["profile_enrichments"]
    assert exported["topics"] == ["food", "films", "family_life", "hometowns"]
    assert "input_hash" not in exported
    await api.post("/v1/me/deletion", json={"confirm": True}, headers=bearer(session))
    later = utcnow() + timedelta(days=test_settings.deletion_grace_days, minutes=1)
    await sweep(engine, test_settings, now=later)
    async with AsyncSession(engine) as db:
        left = await db.scalar(
            select(func.count())
            .select_from(ProfileEnrichment)
            .where(ProfileEnrichment.user_id == uid(session))
        )
    assert left == 0


async def test_answers_never_reach_the_logs(
    api: AsyncClient,
    sessions: async_sessionmaker[AsyncSession],
    redis: Redis,
    roomy: Settings,
    queued: list[uuid.UUID],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    session = await onboarded(api)
    await answer_all(api, session)
    revision = answers_of(await read(api, session))["about_you"]["revision"]
    await put(api, session, "about_you", {"state": "answered", "text": f"food {MARKER}"}, revision=revision)
    await consent(api, session)
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session)) == "ok"
    revision += 1
    await put(
        api,
        session,
        "about_you",
        {"state": "answered", "text": f"{MARKER} [fake:unavailable]"},
        revision=revision,
    )
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(session)) == "unavailable"
    assert MARKER not in caplog.text
    assert "ai_profile ok" in caplog.text  # the run itself is logged, without content


# --- the Celery tasks, as the worker runs them -------------------------------------------------------
async def test_the_worker_tasks_run_the_job_and_sweep_up_lost_ones(
    api: AsyncClient,
    engine: AsyncEngine,
    roomy: Settings,
    queued: list[uuid.UUID],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio

    from heloyu.modules.enrichment import tasks

    monkeypatch.setattr(tasks, "get_settings", lambda: roomy)
    session = await ready_person(api, queued)
    queued.clear()
    # Celery runs each task in a thread with no event loop, as here.
    swept = await asyncio.to_thread(lambda: tasks.sweep.apply().get())
    assert swept >= 1
    assert uid(session) in queued
    outcome = await asyncio.to_thread(lambda: tasks.enrich.apply(args=[str(uid(session))]).get())
    assert outcome == "ok"
    row = await row_of(engine, uid(session))
    assert row is not None
    assert row.state == "ready"


async def test_page_rewrite_cap_export_notice_and_deletion(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings, queued: list[uuid.UUID]
) -> None:
    from heloyu.modules.profiles.models import ProfilePage

    me = await ready_person(api, queued)
    headers = bearer(me)
    path = "/v1/me/profile/page"

    async def write(body: dict[str, Any]) -> dict[str, Any]:
        response = await api.post(path, json=body, headers=headers)
        assert response.status_code == 200
        result: dict[str, Any] = response.json()
        return result

    page = await write({"action": "prepare"})
    assert page["state"] == "draft"
    for _ in range(3):
        page = await write({"action": "rewrite", "section": "headline", "revision": page["revision"]})
        assert page["state"] == "draft"
    capped = await write({"action": "rewrite", "section": "headline", "revision": page["revision"]})
    assert capped["state"] == "unavailable"
    assert (await write({"action": "prepare"}))["draft"] == page["draft"]
    for change in (
        {"action": "edit", "section": "headline", "text": "mail@test.example"},
        {"action": "remove", "section": "secret"},
        {"action": "visibility", "section": "ask"},
    ):
        assert (
            await api.post(path, json={**change, "revision": page["revision"]}, headers=headers)
        ).status_code == 422
    assert (await api.post("/v1/me/export", headers=headers)).status_code == 202
    download = (await api.post("/v1/me/export/link", headers=headers)).json()["path"]
    with zipfile.ZipFile(io.BytesIO((await api.get(download)).content)) as archive:
        data = json.loads(archive.read("heloyu-data.json"))
    assert any(item["document_version"] == "introductions-1" for item in data["consent_records"])
    assert {item["language"] for item in data["profile_pages"]} == {"en", "ar"}
    await api.post("/v1/me/deletion", json={"confirm": True}, headers=headers)
    await sweep(
        engine, test_settings, now=utcnow() + timedelta(days=test_settings.deletion_grace_days, minutes=1)
    )
    async with AsyncSession(engine) as db:
        assert await db.scalar(select(ProfilePage).where(ProfilePage.user_id == uid(me))) is None
        assert await db.scalar(select(ConsentRecord).where(ConsentRecord.user_id == uid(me))) is None


async def test_stop_does_not_wait_for_page(
    api: AsyncClient, queued: list[uuid.UUID], monkeypatch: pytest.MonkeyPatch, engine: AsyncEngine
) -> None:
    import asyncio

    from heloyu.modules.profiles import page
    from heloyu.modules.profiles.models import ProfilePage

    me = await ready_person(api, queued)
    started, release = asyncio.Event(), asyncio.Event()

    async def slow(settings: Settings, facts: list[str], rewrite: str | None) -> page.Draft:
        started.set()
        await release.wait()
        return page.fake(facts, False)

    monkeypatch.setattr(page, "generate", slow)
    running = asyncio.create_task(
        api.post("/v1/me/profile/page", headers=bearer(me), json={"action": "prepare"})
    )
    await asyncio.wait_for(started.wait(), 5)
    from heloyu.modules.accounts.models import User

    async def lock_user() -> None:
        async with AsyncSession(engine) as db:
            assert await db.get(User, uid(me), with_for_update=True)

    lock = asyncio.create_task(lock_user())
    unlocked, _ = await asyncio.wait([lock], timeout=1)
    stopping = asyncio.create_task(consent(api, me, False))
    done, _ = await asyncio.wait([stopping], timeout=2)
    release.set()
    await stopping
    response = await running
    await lock
    assert unlocked
    assert done
    assert response.status_code == 409
    async with AsyncSession(engine) as db:
        assert await db.get(ProfilePage, (uid(me), "en")) is None


async def test_edited_translation_refresh(api: AsyncClient, queued: list[uuid.UUID]) -> None:
    me = await ready_person(api, queued)

    async def write(**kwargs: Any) -> dict[str, Any]:
        r = await api.post("/v1/me/profile/page", headers=bearer(me), json=kwargs)
        assert r.status_code == 200
        result: dict[str, Any] = r.json()
        return result

    draft = await write(action="prepare")
    edit = await write(action="edit", section="headline", text="I love music", revision=draft["revision"])
    refreshed = await write(action="prepare")
    assert refreshed["translations"]["ar"]["headline"] == "أحب الموسيقى"
    assert refreshed["published"] == {}
    assert refreshed["revision"] >= edit["revision"]
    assert (await write(action="approve", revision=refreshed["revision"]))["state"] == "approved"


async def test_independent_budgets(redis: Redis, test_settings: Settings) -> None:
    settings = test_settings.model_copy(
        update={
            "ai_profile_daily_calls": await today(redis, "calls") + 1,
            "ai_questions_daily_calls": await today(redis, "questions") + 1,
            "ai_pages_daily_calls": await today(redis, "pages") + 1,
        }
    )
    who = uuid.uuid4()
    for purpose in ("question", "page", "person"):
        assert await enrichment._within_caps(redis, settings, who, purpose=purpose)
        assert not await enrichment._within_caps(redis, settings, who, purpose=purpose)


async def test_measured_onboarding_and_owner_validation(
    api: AsyncClient,
    redis: Redis,
    sessions: async_sessionmaker[AsyncSession],
    roomy: Settings,
    queued: list[uuid.UUID],
) -> None:
    me = await onboarded(api)
    headers = bearer(me)
    await consent(api, me)
    buckets = ("questions", "pages", "calls")
    before = {k: await today(redis, k) for k in buckets}
    for code, body in ANSWERS.items():
        if code in ("about_you", "enjoy_talking", "partner_qualities"):
            res = await api.post(f"/v1/me/questions/{code}/prepare", headers=headers)
            assert res.status_code == 200
        assert (await put(api, me, code, body)).status_code == 200
    assert await enrichment.run(sessions, redis, Counting(), roomy, uid(me)) == "ok"
    path = "/v1/me/profile/page"
    draft = (await api.post(path, json={"action": "prepare"}, headers=headers)).json()
    assert draft["state"] == "draft"
    assert {k: await today(redis, k) - before[k] for k in buckets} == {"questions": 3, "pages": 1, "calls": 1}
    edit = {"action": "edit", "section": "headline", "revision": draft["revision"]}
    for text, reason in [
        ("My phone is 0123456789", "contact"),
        ("أحب الحديث عن الدين", "topic"),
        ("x" * 61, "length"),
        ("", "empty"),
    ]:
        result = await api.post(path, json={**edit, "text": text}, headers=headers)
        assert result.status_code == 422
        assert result.json()["error"]["fields"]["text"] == [reason]
    edited = await api.post(path, json={**edit, "text": "أحب مشاهدة Netflix منذ 3 سنوات"}, headers=headers)
    assert edited.status_code == 200
    assert edited.json()["draft"]["headline"] == "أحب مشاهدة Netflix منذ 3 سنوات"


async def test_approval_before_translation_uses_only_published_source(
    api: AsyncClient, queued: list[uuid.UUID], engine: AsyncEngine
) -> None:
    from heloyu.modules.accounts.models import User
    from heloyu.modules.profiles.page import public_page

    me = await ready_person(api, queued)

    async def write(**kwargs: Any) -> dict[str, Any]:
        response = await api.post("/v1/me/profile/page", headers=bearer(me), json=kwargs)
        assert response.status_code == 200
        obj: dict[str, Any] = response.json()
        return obj

    async def headline() -> str:
        async with AsyncSession(engine) as db:
            owner = await db.get(User, uid(me))
            assert owner
            return (await public_page(db, owner, "ar", "match", False))["headline"]

    draft = await write(action="prepare")
    changed = await write(action="edit", section="headline", text="I love music", revision=draft["revision"])
    await write(action="approve", revision=changed["revision"])
    assert await headline() == "I love music"
    pending = await write(action="prepare")
    assert pending["state"] == "draft"
    assert await headline() == "I love music"
    await write(action="approve", revision=pending["revision"])
    assert await headline() == "أحب الموسيقى"
