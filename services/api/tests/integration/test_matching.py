"""The matching engine against the real test database and Redis (4.3; MAT-04, 05, 13, 14, 15).

Acceptance (docs/phase-4-status.md, 4.3): people are loaded from PostgreSQL with only permitted
features; every hard filter holds both ways; AI suggestions count only with consent and matching never
calls a provider; rankings are reproducible; the cache holds ids and scores only, misses when the
person's inputs change, is dropped on `forget`, and is bypassed when Redis is down; `recheck` reads
PostgreSQL, never the cache. Other tests' people share this database, so assertions are about these
people, never about the whole list.
"""

import json
import uuid
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts.models import User
from heloyu.modules.enrichment import providers
from heloyu.modules.enrichment.models import ProfileEnrichment
from heloyu.modules.introductions import service as introductions  # registers the waiting pool
from heloyu.modules.matching import cache, search, service
from heloyu.modules.matching.engine import rank as rank_module
from heloyu.modules.profiles import page
from heloyu.modules.profiles.models import ProfilePage
from heloyu.modules.questions import smart
from heloyu.modules.questions.service import ready_for_matching, ready_many
from heloyu.modules.safety.models import Block
from tests.support.accounts import bearer, register_and_verify
from tests.support.onboarding import PROFILE

pytestmark = [
    pytest.mark.usefixtures("retire_new_people"),
    pytest.mark.integration,
    pytest.mark.covers("matching", "questions", "enrichment", "safety"),
]

NOT_SURE = {"state": "not_sure", "revision": 0}
QUESTIONS = ("about_you", "talk_style", "enjoy_talking", "partner_qualities", "motivation", "frequency")


async def matchable(
    api: AsyncClient,
    *,
    learns: str = "ar",
    speaks: tuple[str, ...] = ("en",),
    level: str = "b1",
    answers: bool = True,
    **preferences: Any,
) -> dict[str, Any]:
    """A person through onboarding and, unless `answers=False`, every question ("Not sure yet")."""
    session = await register_and_verify(api)
    country = preferences.pop("home_country", "GB")
    body = {
        "gender": "prefer_not",
        "interests": ["food"],
        "modes": ["text"],
        "formats": ["partner", "circle"],
        "usually_free": ["evenings"],
        "comfortable_with": "anyone",
        "scope": "world",
        "timezone": "Europe/Dublin",
        **preferences,
    }
    languages = {
        "targets": [{"code": learns, "level": level}],
        "active": learns,
        "spoken": list(speaks),
        "spoken_levels": dict.fromkeys(speaks, "c1"),
    }
    for path, payload in (
        ("/v1/me/languages", languages),
        ("/v1/me/profile", PROFILE | {"home_country": country}),
        ("/v1/me/preferences", body),
    ):
        response = await api.put(path, json=payload, headers=bearer(session))
        assert response.status_code == 200, (path, response.text)
    from tests.support.onboarding import activate

    await activate(api, session)
    if not answers:
        for enabled in (False, True):
            result = await api.put(
                "/v1/me/ai-profile/notice",
                headers=bearer(session),
                json={"version": "introductions-3", "enabled": enabled, "delete_answers": not enabled},
            )
            assert result.status_code == 200
    return session


def uid(session: dict[str, Any]) -> uuid.UUID:
    return uuid.UUID(session["account"]["id"])


@pytest.fixture
async def redis(test_settings: Any) -> Any:
    client = Redis.from_url(str(test_settings.redis_url))
    yield client
    await client.aclose()


async def found(
    engine: AsyncEngine, redis: Redis, who: dict[str, Any], format: str = "partner"
) -> list[uuid.UUID]:
    async with AsyncSession(engine) as db:
        await cache.forget(redis, uid(who))  # every call here computes fresh unless a test says otherwise
        return [item.id for item in await search.ranked_for(db, redis, uid(who), format)]


async def recheck(
    engine: AsyncEngine, a: dict[str, Any], b: dict[str, Any], format: str = "partner"
) -> str | None:
    async with AsyncSession(engine) as db:
        return await service.recheck(db, uid(a), uid(b), format)


# --- loading and readiness ---------------------------------------------------------------------------
async def test_two_complementary_ready_people_find_each_other(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",), timezone="Africa/Cairo")
    assert uid(omar) in await found(engine, redis, lina)
    assert uid(lina) in await found(engine, redis, omar)
    assert await recheck(engine, lina, omar) is None
    assert await recheck(engine, omar, lina) is None


async def test_unfinished_questions_keep_someone_out_both_ways(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    lina = await matchable(api)
    unfinished = await matchable(api, learns="en", speaks=("ar",), answers=False)
    assert uid(unfinished) not in await found(engine, redis, lina)
    assert await found(engine, redis, unfinished) == []
    assert await recheck(engine, lina, unfinished) == "not_ready"


async def test_the_bulk_readiness_check_agrees_with_the_single_one(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    ready = await matchable(api)
    not_ready = await matchable(api, answers=False)
    onboarding = await register_and_verify(api)
    ids = [uid(ready), uid(not_ready), uid(onboarding), uuid.uuid4()]
    async with AsyncSession(engine) as db:
        bulk = await ready_many(db, ids)
        for user_id in ids[:3]:
            user = await db.get(User, user_id)
            assert user is not None
            assert (user_id in bulk) == await ready_for_matching(db, user)
        assert await ready_many(db, []) == set()
    assert bulk == {uid(ready)}


# --- hard filters from the database ------------------------------------------------------------------
async def test_a_block_either_way_keeps_both_apart(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",))
    async with AsyncSession(engine) as db:
        db.add(Block(blocker_id=uid(omar), blocked_id=uid(lina)))
        await db.commit()
    assert uid(omar) not in await found(engine, redis, lina)
    assert uid(lina) not in await found(engine, redis, omar)
    assert await recheck(engine, lina, omar) == "excluded"


async def test_pausing_matching_takes_someone_out(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",))
    paused = await api.patch("/v1/me/settings", json={"matching_paused": True}, headers=bearer(omar))
    assert paused.status_code == 200, paused.text
    assert uid(omar) not in await found(engine, redis, lina)
    assert await found(engine, redis, omar) == []
    assert await recheck(engine, lina, omar) == "paused"


async def test_comfort_and_scope_come_from_the_profile_and_preferences(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    lina = await matchable(api, comfortable_with="women", gender="woman")
    woman = await matchable(api, learns="en", speaks=("ar",), gender="woman")
    man = await matchable(api, learns="en", speaks=("ar",), gender="man")
    unsaid = await matchable(api, learns="en", speaks=("ar",))
    results = await found(engine, redis, lina)
    assert uid(woman) in results
    assert uid(man) not in results
    assert uid(unsaid) not in results
    assert await recheck(engine, man, lina) == "comfort"  # and from his side too

    in_egypt = await matchable(api, scope="country", home_country="EG")
    egyptian = await matchable(api, learns="en", speaks=("ar",), home_country="EG")
    irish = await matchable(api, learns="en", speaks=("ar",), home_country="IE")
    results = await found(engine, redis, in_egypt)
    assert uid(egyptian) in results
    assert uid(irish) not in results
    assert uid(in_egypt) not in await found(engine, redis, irish)  # her scope binds the other side too


async def test_a_language_on_the_waiting_list_is_not_matched_yet(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    learns_egyptian = await matchable(api, learns="arz")
    speaker = await matchable(api, learns="en", speaks=("arz",))
    assert await found(engine, redis, learns_egyptian) == []
    assert await recheck(engine, learns_egyptian, speaker) == "language_closed"


async def test_a_dialect_speaker_helps_an_arabic_learner_below_an_exact_match(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    lina = await matchable(api)
    exact = await matchable(api, learns="en", speaks=("ar",))
    dialect = await matchable(api, learns="en", speaks=("arz",))
    async with AsyncSession(engine) as db:
        people = await service.load_people(db, [uid(lina), uid(exact), uid(dialect)])
    ranked = rank_module.rank(
        people[uid(lina)], [people[uid(dialect)], people[uid(exact)]], "partner", utcnow()
    )
    assert [item.id for item in ranked] == [uid(exact), uid(dialect)]


async def test_formats_and_circles(api: AsyncClient, engine: AsyncEngine, redis: Redis) -> None:
    partner_only = await matchable(api, formats=["partner"])
    other_learner = await matchable(api)
    assert await recheck(engine, partner_only, other_learner, "circle") == "format"
    circle_a = await matchable(api, formats=["circle"])
    assert uid(other_learner) in await found(engine, redis, circle_a, "circle")
    assert await found(engine, redis, circle_a, "partner") == []


# --- AI suggestions: consent only, never a call -----------------------------------------------------------
async def test_ai_suggestions_count_only_with_consent(api: AsyncClient, engine: AsyncEngine) -> None:
    lina = await matchable(api)
    assert (
        await api.put(
            "/v1/me/ai-profile/notice",
            json={"version": "introductions-3", "enabled": False},
            headers=bearer(lina),
        )
    ).status_code == 200
    async with AsyncSession(engine) as db:
        db.add(
            ProfileEnrichment(
                user_id=uid(lina),
                state="ready",
                input_hash="x",
                topics=["food"],
                motivations=["family"],
                removed=[],
            )
        )
        await db.commit()
        person = (await service.load_people(db, [uid(lina)]))[uid(lina)]
    assert person.topics == frozenset()  # a row without consent is ignored
    consent = await api.put(
        "/v1/me/ai-profile/notice", json={"version": "introductions-3", "enabled": True}, headers=bearer(lina)
    )
    assert consent.status_code == 200
    async with AsyncSession(engine) as db:
        row = await db.get(ProfileEnrichment, uid(lina))
        if row is None:  # opting in found the same input: put the ready suggestions back
            db.add(
                ProfileEnrichment(
                    user_id=uid(lina), state="ready", input_hash="x", topics=["food"], removed=[]
                )
            )
        else:
            row.state, row.topics, row.removed = "ready", ["food", "music"], ["topics:music"]
        await db.commit()
        person = (await service.load_people(db, [uid(lina)]))[uid(lina)]
    assert person.topics == frozenset({"food"})  # what the person removed never counts


async def test_matching_never_calls_an_ai_provider(
    api: AsyncClient, engine: AsyncEngine, redis: Redis, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("matching called an AI provider")

    for target in (providers.FakeEnricher, providers.OpenAIEnricher):
        monkeypatch.setattr(target, "enrich", refuse)
    monkeypatch.setattr(providers, "enricher_for", refuse)
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",))
    for writer in (smart.Fake, smart.Remote):
        monkeypatch.setattr(writer, "write", refuse)
        monkeypatch.setattr(writer, "allowed", refuse)
    monkeypatch.setattr(page, "generate", refuse)
    ids = [uid(lina), uid(omar)]
    before = await found(engine, redis, lina)
    async with AsyncSession(engine) as db:
        inputs = await service.load_people(db, ids)
        for person_id in ids:
            db.add(
                ProfilePage(
                    user_id=person_id,
                    language="en",
                    model="fake",
                    inputs={},
                    draft={"headline": "I like music"},
                    published={"headline": "I like cooking"},
                    tiers={"headline": "matches"},
                )
            )
        await db.commit()
    async with AsyncSession(engine) as db:
        assert await service.load_people(db, ids) == inputs
    assert await found(engine, redis, lina) == before
    for _ in range(3):  # repeated matching, refreshes and rechecks
        assert uid(omar) in await found(engine, redis, lina)
        assert await recheck(engine, lina, omar) is None
    assert uid(lina) in await found(engine, redis, omar, "partner")


# --- reproducibility and the cache -----------------------------------------------------------------
async def test_the_same_inputs_give_the_same_ranking(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    lina = await matchable(api, interests=["food", "music"])
    for _ in range(3):
        await matchable(api, learns="en", speaks=("ar",), interests=["music"])
    first = await found(engine, redis, lina)
    assert first == await found(engine, redis, lina)


async def test_the_cache_holds_ids_and_scores_only_and_is_used_until_inputs_change(
    api: AsyncClient, engine: AsyncEngine, redis: Redis, monkeypatch: pytest.MonkeyPatch
) -> None:
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",))
    await cache.forget(redis, uid(lina))
    calls: list[int] = []
    real_rank = rank_module.rank

    def counting(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return real_rank(*args, **kwargs)

    monkeypatch.setattr(search, "rank", counting)
    async with AsyncSession(engine) as db:
        first = await search.ranked_for(db, redis, uid(lina), "partner")
        second = await search.ranked_for(db, redis, uid(lina), "partner")
    assert first == second
    assert len(calls) == 1  # the second came from the cache
    raw = await redis.get(cache.key(uid(lina), "partner"))
    assert raw is not None
    stored = json.loads(raw)
    assert set(stored) == {"inputs", "ranked"}
    assert all(len(item) == 3 for item in stored["ranked"])
    assert b"Lina" not in raw  # ids and scores only, never a profile
    assert 0 < await redis.ttl(cache.key(uid(lina), "partner")) <= cache.TTL_SECONDS
    assert uid(omar) in {item.id for item in first}

    # Her own inputs change: the cached ranking no longer applies.
    changed = await api.put(
        "/v1/me/preferences",
        json={
            "gender": "prefer_not",
            "interests": ["music"],
            "modes": ["text"],
            "formats": ["partner", "circle"],
            "usually_free": ["evenings"],
            "comfortable_with": "anyone",
            "scope": "world",
            "timezone": "Europe/Dublin",
        },
        headers=bearer(lina),
    )
    assert changed.status_code == 200
    async with AsyncSession(engine) as db:
        await search.ranked_for(db, redis, uid(lina), "partner")
    assert len(calls) == 2
    async with AsyncSession(engine) as db:  # the "waiting" pool is cached apart from everyone
        assert service.POOLS["waiting"] is introductions.waiting_pool
        await search.ranked_for(db, redis, uid(lina), "partner", pool="waiting")
    assert await redis.get(cache.key(uid(lina), "partner", "waiting")) is not None
    await cache.forget(redis)  # nobody: nothing to drop, no error
    await cache.forget(redis, uid(lina))
    assert await redis.get(cache.key(uid(lina), "partner")) is None
    assert await redis.get(cache.key(uid(lina), "partner", "waiting")) is None


async def test_a_cached_ranking_never_overrides_the_database(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",))
    async with AsyncSession(engine) as db:
        await cache.forget(redis, uid(lina))
        assert uid(omar) in {item.id for item in await search.ranked_for(db, redis, uid(lina), "partner")}
        db.add(Block(blocker_id=uid(lina), blocked_id=uid(omar)))
        await db.commit()
    # The ranking may still be cached for a moment; the recheck before any offer reads PostgreSQL.
    assert await recheck(engine, lina, omar) == "excluded"


async def test_without_redis_matching_computes_directly(
    api: AsyncClient, engine: AsyncEngine, free_port: int
) -> None:
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",))
    down = Redis.from_url(f"redis://127.0.0.1:{free_port}/0", socket_connect_timeout=1)
    try:
        async with AsyncSession(engine) as db:
            ranked = await search.ranked_for(db, down, uid(lina), "partner")
        await cache.forget(down, uid(lina))  # no error either
    finally:
        await down.aclose()
    assert uid(omar) in {item.id for item in ranked}


async def test_a_corrupt_cache_entry_is_a_miss(api: AsyncClient, engine: AsyncEngine, redis: Redis) -> None:
    lina = await matchable(api)
    await redis.set(cache.key(uid(lina), "partner"), "not json", ex=60)
    async with AsyncSession(engine) as db:
        person = (await service.load_people(db, [uid(lina)]))[uid(lina)]
        assert await cache.read(redis, person, "partner") is None
    await redis.set(
        cache.key(uid(lina), "partner"), json.dumps({"inputs": cache.inputs_digest(person)}), ex=60
    )
    assert await cache.read(redis, person, "partner") is None


async def test_an_expired_campus_membership_never_widens_the_scope(
    api: AsyncClient, engine: AsyncEngine, redis: Redis
) -> None:
    """Campus with no current membership is unavailable, not World (ACC-06). Loaded directly: the API
    refuses to save Campus without one, so this covers a membership that ended after saving."""
    lina = await matchable(api)
    async with AsyncSession(engine) as db:
        from heloyu.modules.profiles.models import Preferences

        prefs = await db.get(Preferences, uid(lina))
        assert prefs is not None
        prefs.scope = "campus"
        await db.commit()
        person = (await service.load_people(db, [uid(lina)], utcnow() + timedelta(seconds=1)))[uid(lina)]
    assert person.scope == "campus"
    assert person.campus is None
    assert await found(engine, redis, lina) == []


# --- what is loaded, and the hooks later slices use ------------------------------------------------
async def test_real_answers_and_only_the_active_target_are_loaded(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    lina = await matchable(api, answers=False)
    for code, body in (
        ("about_you", {"state": "answered", "text": "Quiet"}),
        ("talk_style", {"state": "answered", "choices": ["listener"]}),
        ("enjoy_talking", {"state": "not_sure"}),
        ("partner_qualities", {"state": "not_sure"}),
        ("motivation", {"state": "answered", "text": "العائلة", "choices": ["family", "travel"]}),
        ("frequency", {"state": "answered", "choices": ["daily"]}),
    ):
        saved = await api.put(f"/v1/me/questions/{code}", json={**body, "revision": 0}, headers=bearer(lina))
        assert saved.status_code == 200, saved.text
    two_targets = {
        "targets": [{"code": "ar", "level": "b1"}, {"code": "fr", "level": "a1"}],
        "active": "ar",
        "spoken": ["en"],
        "spoken_levels": {"en": "native"},
    }
    assert (await api.put("/v1/me/languages", json=two_targets, headers=bearer(lina))).status_code == 200
    async with AsyncSession(engine) as db:
        person = (await service.load_people(db, [uid(lina)]))[uid(lina)]
        assert not person.ready
        person = (await service.load_people(db, [uid(lina)], utcnow() + timedelta(minutes=11)))[uid(lina)]
    assert person.ready
    assert person.talk_style == "listener"
    assert person.motivations == frozenset({"family", "travel"})
    assert person.frequency == "daily"
    assert person.target_level == "b1"  # Arabic, the active one; French is not matched on


async def test_people_without_preferences_or_unknown_ids_are_nobodys_candidates(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    lina = await matchable(api)
    halfway = await register_and_verify(api)
    languages = {
        "targets": [{"code": "en", "level": "a2"}],
        "active": "en",
        "spoken": ["ar"],
        "spoken_levels": {"ar": "native"},
    }
    assert (await api.put("/v1/me/languages", json=languages, headers=bearer(halfway))).status_code == 200
    async with AsyncSession(engine) as db:
        assert await service.load_people(db, []) == {}
        loaded = await service.load_people(db, [uid(halfway), uuid.uuid4()])
        assert loaded == {}
        assert await service.recheck(db, uid(lina), uid(halfway), "partner") == "not_ready"
        assert await service.recheck(db, uid(lina), uuid.uuid4(), "partner") == "not_ready"


async def test_exclusions_capacity_and_waiting_from_later_slices_are_applied(
    api: AsyncClient, engine: AsyncEngine, redis: Redis, monkeypatch: pytest.MonkeyPatch
) -> None:
    lina = await matchable(api)
    omar = await matchable(api, learns="en", speaks=("ar",))
    sami = await matchable(api, learns="en", speaks=("ar",))
    since = utcnow() - timedelta(days=3)

    async def cooldown(session: AsyncSession, ids: Any, now: Any) -> dict[uuid.UUID, set[uuid.UUID]]:
        return {uid(lina): {uid(omar)}}

    async def has_partner(session: AsyncSession, ids: Any, settings: Any) -> dict[uuid.UUID, set[str]]:
        return {uid(sami): {"partner"}}

    async def waiting(session: AsyncSession, ids: Any) -> dict[uuid.UUID, Any]:
        return {uid(lina): since}

    monkeypatch.setattr(service, "EXCLUSIONS", [cooldown])
    monkeypatch.setattr(service, "FULL_FORMATS", [has_partner])
    monkeypatch.setattr(service, "WAITING", [waiting])
    assert await recheck(engine, omar, lina) == "excluded"  # whichever side holds the exclusion
    assert await recheck(engine, lina, sami) == "capacity"
    assert await found(engine, redis, sami) == []  # no room for a partner: not searched at all
    async with AsyncSession(engine) as db:
        person = (await service.load_people(db, [uid(lina)]))[uid(lina)]
    assert person.waiting_since == since
    assert person.free_formats == frozenset({"partner", "circle"})


@pytest.mark.parametrize("status", ["pending", "failed", "working"])
async def test_no_tags_until_available_and_bounded_wait(
    api: AsyncClient, engine: AsyncEngine, status: str
) -> None:
    person = await matchable(api)
    me = uid(person)
    start = utcnow()
    async with AsyncSession(engine) as db:
        assert await db.get(ProfileEnrichment, me) is None
        row = ProfileEnrichment(
            user_id=me, state=status, input_hash="scheduled", removed=[], requested_at=start
        )
        db.add(row)
        await db.commit()
        assert not (await service.load_people(db, [me], start + timedelta(seconds=599)))[me].ready
        after = (await service.load_people(db, [me], start + timedelta(seconds=600)))[me]
        assert after.ready
        assert after.topics == frozenset()
        row.state = "ready"
        row.topics = ["cooking"]
        await db.commit()
        late = (await service.load_people(db, [me], start + timedelta(minutes=11)))[me]
        assert late.topics == frozenset({"cooking"})
