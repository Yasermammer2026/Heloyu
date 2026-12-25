"""Onboarding and preferences against the real test services (Phase 3.4, V3 pp. 4-7).

Acceptance: an adult completes onboarding with no optional data; leaving at any point resumes at the first
unanswered step with saved answers; invalid input is refused server-side with named fields; Campus needs a
membership; Country needs a self-declared home country; the promise records the 18+ attestation and the
community rules, and Spark is optional; only the account owner can read or change any of it.
"""

import uuid
from datetime import date
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.modules.accounts.models import AccountStatus, ConsentRecord, User
from heloyu.modules.audit.models import AuditEvent
from heloyu.modules.profiles.models import Preferences, Profile, UserInterest, UserLanguage
from tests.support.accounts import LEGAL, bearer, new_email, register_and_verify, sign_in
from tests.support.oauth import browser_sign_in
from tests.support.onboarding import AGREEMENT, activate

pytestmark = [pytest.mark.integration, pytest.mark.covers("profiles", "accounts", "languages", "audit")]

LANGUAGES = {
    "targets": [{"code": "ar", "level": "b1"}],
    "active": "ar",
    "spoken": ["en", "fr"],
    "spoken_levels": {"en": "native", "fr": "b2"},
}
PROFILE = {
    "display_name": "Lina",
    "home_region": "Dublin",
    "days": "Nurse",
    "home_country": "IE",
    "three_words": "Night shifts · sea swims · tea",
}
PREFERENCES = {
    "gender": "prefer_not",
    "interests": ["food", "family", "philosophy"],
    "modes": ["text", "voice"],
    "formats": ["partner", "circle"],
    "usually_free": ["evenings", "weekends"],
    "comfortable_with": "anyone",
    "scope": "world",
    "timezone": "Europe/Dublin",
}
COMPLETE = AGREEMENT


async def step(api: AsyncClient, session: dict[str, Any]) -> str:
    response = await api.get("/v1/me/onboarding", headers=bearer(session))
    assert response.status_code == 200, response.text
    result: str = response.json()["step"]
    return result


async def onboard(api: AsyncClient, session: dict[str, Any], **parts: dict[str, Any]) -> None:
    for path, body in (
        ("/v1/me/languages", parts.get("languages", LANGUAGES)),
        ("/v1/me/profile", parts.get("profile", PROFILE)),
        ("/v1/me/preferences", parts.get("preferences", PREFERENCES)),
    ):
        response = await api.put(path, json=body, headers=bearer(session))
        assert response.status_code == 200, response.text


# --- the journey ---------------------------------------------------------------------------------
async def test_full_onboarding_saves_everything_and_activates_the_account(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await register_and_verify(api)
    assert await step(api, session) == "languages"
    languages = await api.put("/v1/me/languages", json=LANGUAGES, headers=bearer(session))
    assert languages.json()["step"] == "you"
    target = languages.json()["languages"]["targets"][0]
    assert (target["language"]["code"], target["level"], target["active"]) == ("ar", "b1", True)
    assert [spoken["code"] for spoken in languages.json()["languages"]["spoken"]] == ["en", "fr"]

    profile = await api.put("/v1/me/profile", json=PROFILE, headers=bearer(session))
    assert profile.json()["step"] == "rhythm"
    preferences = await api.put(
        "/v1/me/preferences", json=PREFERENCES | {"gender": "woman"}, headers=bearer(session)
    )
    state = preferences.json()
    assert state["step"] == "promise"
    assert state["profile"] == {**PROFILE, "gender": "woman"}
    assert state["preferences"] == {k: v for k, v in PREFERENCES.items() if k != "gender"} | {
        "frequency": None
    }

    await activate(api, session)
    assert (await api.get("/v1/me", headers=bearer(session))).json()["status"] == "active"

    user_id = uuid.UUID(session["account"]["id"])
    async with AsyncSession(engine) as check:
        user = await check.get(User, user_id)
        assert user is not None
        assert user.date_of_birth is not None
        assert user.onboarded_at is not None
        kinds = set(
            await check.execute(
                select(ConsentRecord.kind, ConsentRecord.document_version).where(
                    ConsentRecord.user_id == user_id
                )
            )
        )
        events = list(await check.scalars(select(AuditEvent.action).where(AuditEvent.subject_id == user_id)))
    assert ("adult_attestation", None) not in kinds
    assert ("community_rules", LEGAL) in kinds
    assert "ai_assist" not in {kind for kind, _ in kinds}, "Spark stays off unless chosen"
    assert "account.onboarded" in events


async def test_an_adult_can_finish_with_no_optional_answers_and_choose_spark(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await register_and_verify(api)
    minimal_languages = {
        "targets": [{"code": "es", "level": "unknown"}],
        "active": "es",
        "spoken": ["ar"],
        "spoken_levels": {"ar": "native"},
    }
    minimal_preferences = {
        "gender": "prefer_not",
        "interests": ["food"],
        "modes": ["text"],
        "formats": ["partner"],
        "timezone": "Africa/Cairo",
    }
    await onboard(
        api,
        session,
        languages=minimal_languages,
        profile={"display_name": "س", "home_country": "EG"},
        preferences=minimal_preferences,
    )
    state = (await api.get("/v1/me/onboarding", headers=bearer(session))).json()
    assert state["profile"]["home_region"] is None
    assert state["preferences"] == {
        "interests": ["food"],
        "modes": ["text"],
        "formats": ["partner"],
        "usually_free": [],
        "comfortable_with": "anyone",
        "scope": "world",
        "timezone": "Africa/Cairo",
        "frequency": None,
    }
    await activate(api, session)
    assert (await api.get("/v1/me/onboarding", headers=bearer(session))).json()["spark"] is False
    done = await api.patch("/v1/me/settings", json={"spark": True}, headers=bearer(session))
    assert done.status_code == 200
    assert (await api.get("/v1/me/onboarding", headers=bearer(session))).json()["spark"] is True


async def test_leaving_mid_way_resumes_at_the_same_step_with_the_answers(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    await api.put("/v1/me/languages", json=LANGUAGES, headers=bearer(session))
    await api.put("/v1/me/profile", json=PROFILE, headers=bearer(session))
    again = await sign_in(api, session["email"])  # a new session, as after the app was closed
    state = (await api.get("/v1/me/onboarding", headers=bearer(again))).json()
    assert state["step"] == "rhythm"
    assert state["profile"]["display_name"] == "Lina"
    assert state["languages"]["targets"][0]["language"]["code"] == "ar"
    assert state["preferences"] is None


async def test_answers_are_named_in_the_account_language(api: AsyncClient) -> None:
    session = await register_and_verify(api, language="ar")
    state = (await api.put("/v1/me/languages", json=LANGUAGES, headers=bearer(session))).json()
    assert state["languages"]["targets"][0]["language"]["name"] == "العربية"
    assert [spoken["name"] for spoken in state["languages"]["spoken"]] == ["الإنجليزية", "الفرنسية"]


# --- languages -----------------------------------------------------------------------------------
async def test_several_targets_with_one_active_and_saving_again_replaces(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await register_and_verify(api)
    body = {
        "targets": [{"code": "ar", "level": "a2"}, {"code": "arz", "level": "beginner"}],
        "active": "ARZ",
        "spoken": ["en"],
        "spoken_levels": {"en": "native"},
    }
    state = (await api.put("/v1/me/languages", json=body, headers=bearer(session))).json()
    assert [(t["language"]["code"], t["active"]) for t in state["languages"]["targets"]] == [
        ("ar", False),
        ("arz", True),
    ]
    await api.put("/v1/me/languages", json=LANGUAGES, headers=bearer(session))
    async with AsyncSession(engine) as check:
        rows = await check.scalar(
            select(func.count())
            .select_from(UserLanguage)
            .where(UserLanguage.user_id == uuid.UUID(session["account"]["id"]))
        )
    assert rows == 3  # ar target + en, fr spoken


@pytest.mark.parametrize(
    ("body", "fields"),
    [
        (
            LANGUAGES | {"targets": [{"code": "ar", "level": "b1"}, {"code": "AR", "level": "a1"}]},
            {"targets": ["duplicate"]},
        ),
        (LANGUAGES | {"spoken": ["en", "EN"]}, {"spoken": ["duplicate"]}),
        (LANGUAGES | {"active": "es"}, {"active": ["not_a_target"]}),
        (
            LANGUAGES | {"targets": [{"code": "xx", "level": "b1"}], "active": "xx"},
            {"targets": ["unknown_language"]},
        ),
        (LANGUAGES | {"spoken": ["klingon"]}, {"spoken": ["unknown_language"]}),
        (LANGUAGES | {"spoken": ["ar"]}, {"spoken": ["also_a_target"]}),
    ],
)
async def test_language_problems_are_named(
    api: AsyncClient, body: dict[str, Any], fields: dict[str, list[str]]
) -> None:
    session = await register_and_verify(api)
    response = await api.put("/v1/me/languages", json=body, headers=bearer(session))
    assert response.status_code == 422
    assert response.json()["error"]["fields"] == fields
    assert await step(api, session) == "languages"


@pytest.mark.parametrize(
    "body",
    [
        LANGUAGES | {"spoken": []},
        LANGUAGES | {"targets": []},
        LANGUAGES | {"targets": [{"code": "ar", "level": "fluent"}]},
        LANGUAGES | {"targets": [{"code": f"l{i}", "level": "a1"} for i in range(6)]},
    ],
)
async def test_malformed_language_answers_are_refused(api: AsyncClient, body: dict[str, Any]) -> None:
    session = await register_and_verify(api)
    response = await api.put("/v1/me/languages", json=body, headers=bearer(session))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


# --- you ----------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("profile", "fields"),
    [
        ({"display_name": "   "}, {"display_name": ["required"]}),
        ({"display_name": "x" * 41}, {"display_name": ["too_long"]}),
        ({"display_name": "Lina\u202e"}, {"display_name": ["hidden_characters"]}),
        ({"display_name": "Lina", "home_country": "XX"}, {"home_country": ["unknown_country"]}),
        ({"display_name": "Lina", "days": "a\x00b"}, {"days": ["hidden_characters"]}),
    ],
)
async def test_profile_problems_are_named(
    api: AsyncClient, profile: dict[str, Any], fields: dict[str, list[str]]
) -> None:
    session = await register_and_verify(api)
    response = await api.put("/v1/me/profile", json={"home_country": "IE"} | profile, headers=bearer(session))
    assert response.status_code == 422
    assert response.json()["error"]["fields"] == fields


async def test_profile_text_is_tidied_and_optional_answers_can_be_cleared(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    await api.put("/v1/me/profile", json=PROFILE, headers=bearer(session))
    tidy = {
        "display_name": "  " + "ل" * 40 + "  ",
        "home_region": "  القاهرة   الجديدة ",
        "days": "",
        "home_country": "EG",
    }
    state = (await api.put("/v1/me/profile", json=tidy, headers=bearer(session))).json()
    assert state["profile"]["display_name"] == "ل" * 40
    assert state["profile"]["home_region"] == "القاهرة الجديدة"
    assert (state["profile"]["days"], state["profile"]["home_country"], state["profile"]["three_words"]) == (
        None,
        "EG",
        None,
    )


# --- rhythm ------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("change", "fields"),
    [
        ({"interests": ["food", "knitting"]}, {"interests": ["unknown_interest"]}),
        ({"timezone": "Mars/Olympus"}, {"timezone": ["unknown_time_zone"]}),
        ({"scope": "country"}, {"home_country": ["required_for_country_scope"]}),
        ({"interests": ["bad_code"]}, {"interests": ["unknown_interest"]}),
    ],
)
async def test_preference_problems_are_named(
    api: AsyncClient, change: dict[str, Any], fields: dict[str, list[str]]
) -> None:
    session = await register_and_verify(api)
    response = await api.put("/v1/me/preferences", json=PREFERENCES | change, headers=bearer(session))
    assert response.status_code == 422
    assert response.json()["error"]["fields"] == fields


@pytest.mark.parametrize(
    "change",
    [
        {"modes": []},
        {"formats": []},
        {"modes": ["smoke"]},
        {"comfortable_with": "nobody"},
        {"gender": "x"},
        {"usually_free": ["noon"]},
    ],
)
async def test_malformed_preferences_are_refused(api: AsyncClient, change: dict[str, Any]) -> None:
    session = await register_and_verify(api)
    response = await api.put("/v1/me/preferences", json=PREFERENCES | change, headers=bearer(session))
    assert response.status_code == 422


async def test_campus_needs_a_verified_university(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    response = await api.put(
        "/v1/me/preferences", json=PREFERENCES | {"scope": "campus"}, headers=bearer(session)
    )
    assert (response.status_code, response.json()["error"]["code"]) == (409, "campus_needs_membership")


async def test_country_scope_keeps_the_self_declared_country_and_repeats_are_merged(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    assert (
        await api.put("/v1/me/profile", json=PROFILE | {"home_country": "ie"}, headers=bearer(session))
    ).status_code == 200
    body = PREFERENCES | {
        "scope": "country",
        "modes": ["text", "text"],
        "interests": ["Food", "food"],
    }
    state = (await api.put("/v1/me/preferences", json=body, headers=bearer(session))).json()
    assert state["profile"]["home_country"] == "IE"
    assert (state["preferences"]["modes"], state["preferences"]["interests"]) == (["text"], ["food"])


# --- the promise ----------------------------------------------------------------------------------
async def test_the_promise_needs_every_step_first(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    response = await api.post("/v1/me/onboarding/agree", json=COMPLETE, headers=bearer(session))
    assert (response.status_code, response.json()["error"]["fields"]) == (409, {"languages": ["missing"]})
    await api.put("/v1/me/languages", json=LANGUAGES, headers=bearer(session))
    response = await api.post("/v1/me/onboarding/agree", json=COMPLETE, headers=bearer(session))
    assert response.json()["error"]["fields"] == {"you": ["missing"]}


async def test_the_promise_rejects_the_removed_tick_and_requires_current_rules(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    await onboard(api, session)
    no_attestation = await api.post(
        "/v1/me/onboarding/agree", json=COMPLETE | {"adult_attestation": False}, headers=bearer(session)
    )
    assert no_attestation.status_code == 422
    old_rules = await api.post(
        "/v1/me/onboarding/agree",
        json=COMPLETE | {"community_rules_version": "v0"},
        headers=bearer(session),
    )
    assert (old_rules.status_code, old_rules.json()["error"]["code"]) == (409, "legal_version_outdated")
    assert (await api.get("/v1/me", headers=bearer(session))).json()["status"] == "onboarding"
    await activate(api, session)
    again = await api.post("/v1/me/onboarding/complete", json=COMPLETE, headers=bearer(session))
    assert (again.status_code, again.json()["error"]["code"]) == (409, "already_onboarded")


async def test_active_accounts_can_still_edit_their_answers(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    await onboard(api, session)
    await activate(api, session)
    edited = await api.put(
        "/v1/me/profile", json=PROFILE | {"display_name": "Lina A."}, headers=bearer(session)
    )
    assert edited.status_code == 200
    assert edited.json()["profile"]["display_name"] == "Lina A."


# --- who may --------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/v1/me/onboarding", None),
        ("PUT", "/v1/me/languages", LANGUAGES),
        ("PUT", "/v1/me/profile", PROFILE),
        ("PUT", "/v1/me/preferences", PREFERENCES),
        ("POST", "/v1/me/onboarding/agree", COMPLETE),
        ("POST", "/v1/me/onboarding/complete", None),
    ],
)
async def test_onboarding_needs_an_eligible_signed_in_account(
    api: AsyncClient, method: str, path: str, body: dict[str, Any] | None
) -> None:
    anonymous = await api.request(method, path, json=body)
    assert anonymous.status_code == 401
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": new_email("pending"), "email_verified": True}
    )
    exchanged = await api.post(
        "/v1/auth/oauth/exchange",
        json={"auth_code": result.code, "code_verifier": result.verifier, "language": "en"},
    )
    pending = exchanged.json()
    assert pending["account"]["status"] == "pending_eligibility"
    refused = await api.request(method, path, json=body, headers=bearer(pending))
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "eligibility_required")


async def test_each_person_only_changes_their_own_answers(api: AsyncClient) -> None:
    alice, bob = await register_and_verify(api), await register_and_verify(api)
    await onboard(api, alice)
    await api.put("/v1/me/profile", json={"display_name": "Bob", "home_country": "EG"}, headers=bearer(bob))
    alices = (await api.get("/v1/me/onboarding", headers=bearer(alice))).json()
    assert alices["profile"]["display_name"] == "Lina"
    assert (await api.get("/v1/me/onboarding", headers=bearer(bob))).json()["step"] == "languages"


async def test_profile_writes_are_rate_limited(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    statuses = [
        (
            await api.put(
                "/v1/me/profile",
                json={"display_name": f"L{i}", "home_country": "IE"},
                headers=bearer(session),
            )
        ).status_code
        for i in range(121)
    ]
    assert statuses[:120] == [200] * 120
    assert statuses[120] == 429


async def test_deleting_an_account_removes_its_onboarding_data(db_session: AsyncSession) -> None:
    from heloyu.modules.profiles import service
    from heloyu.modules.profiles.schemas import LanguagesIn, PreferencesIn, ProfileIn

    user = User(auth_subject=uuid.uuid4(), status=AccountStatus.ONBOARDING, date_of_birth=date(1990, 1, 1))
    db_session.add(user)
    await db_session.flush()
    await service.set_languages(db_session, user, LanguagesIn.model_validate(LANGUAGES))
    await service.set_profile(db_session, user, ProfileIn.model_validate(PROFILE))
    await service.set_preferences(db_session, user, PreferencesIn.model_validate(PREFERENCES))
    await db_session.delete(user)
    await db_session.flush()
    for model in (Profile, Preferences, UserLanguage, UserInterest):
        count = await db_session.scalar(
            select(func.count()).select_from(model).where(model.user_id == user.id)
        )
        assert count == 0, model.__name__


# --- reference lists -------------------------------------------------------------------------------
async def test_interests_and_countries_are_named_in_english_and_arabic(api: AsyncClient) -> None:
    english = (await api.get("/v1/interests")).json()
    arabic = (await api.get("/v1/interests", params={"locale": "ar"})).json()
    assert [item["code"] for item in english[:8]] == [
        "food",
        "family",
        "philosophy",
        "books",
        "music",
        "football",
        "travel",
        "film",
    ]
    assert arabic[0] == {"code": "food", "name": "الطعام"}
    countries = {
        item["code"]: item["name"]
        for item in (await api.get("/v1/countries", params={"locale": "ar"})).json()
    }
    assert countries["EG"] == "مصر"
    assert "EU" not in countries
    assert (await api.get("/v1/countries", params={"locale": "de"})).status_code == 422


async def test_agreement_is_atomic_versioned_and_never_activates_or_grants_spark(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await register_and_verify(api)
    await onboard(api, session)
    headers = bearer(session)
    endpoint = "/v1/me/onboarding/agree"
    complete = "/v1/me/onboarding/complete"
    prepare = "/v1/me/questions/about_you/prepare"
    agreement = {
        "community_rules_version": LEGAL,
        "notice_version": "introductions-3",
    }
    assert (await api.post(complete, headers=headers)).status_code == 409
    assert (await api.post(prepare, headers=headers)).status_code == 409
    invalid_inputs: list[dict[str, object]] = [
        {"notice_version": "introductions-1"},
        {"spark": True},
        {"adult_attestation": False},
    ]
    for invalid in invalid_inputs:
        assert (await api.post(endpoint, json=agreement | invalid, headers=headers)).status_code == 422
    assert (
        await api.post(endpoint, json=agreement | {"community_rules_version": "old"}, headers=headers)
    ).status_code == 409
    assert await step(api, session) == "promise"
    assert (await api.post(prepare, headers=headers)).status_code == 409
    user_id = uuid.UUID(session["account"]["id"])

    async def grants() -> list[str]:
        async with AsyncSession(engine) as db:
            return list(
                await db.scalars(
                    select(ConsentRecord.kind).where(
                        ConsentRecord.user_id == user_id,
                        ConsentRecord.kind.in_(
                            ["adult_attestation", "community_rules", "ai_profile", "ai_assist"]
                        ),
                    )
                )
            )

    assert (
        await api.put(
            "/v1/me/ai-profile/notice", headers=headers, json={"enabled": True, "version": "introductions-3"}
        )
    ).status_code == 409
    assert await grants() == []
    for _ in range(2):
        result = await api.post(endpoint, json=agreement, headers=headers)
        assert result.status_code == 200
        assert result.json()["step"] == "questions"
    assert sorted(await grants()) == ["ai_profile", "community_rules"]
    assert (await api.get("/v1/me", headers=headers)).json()["status"] == "onboarding"
    assert (await api.post(prepare, headers=headers)).status_code == 200
    assert (await api.post(complete, headers=headers)).status_code == 409
    assert await step(api, await sign_in(api, session["email"])) == "questions"


async def test_required_answers_cannot_be_emptied(api: AsyncClient) -> None:
    account = await register_and_verify(api)
    headers = bearer(account)
    for endpoint, payload, field in [
        ("profile", {"display_name": "Lina"}, "home_country"),
        ("languages", LANGUAGES | {"spoken_levels": {"en": "unknown", "fr": "native"}}, "spoken_levels"),
        ("preferences", PREFERENCES | {"interests": []}, "interests"),
        ("preferences", PREFERENCES | {"gender": None}, "gender"),
    ]:
        response = await api.put("/v1/me/" + endpoint, json=payload, headers=headers)
        assert response.status_code == 422
        assert field in response.json()["error"]["fields"]


async def test_active_owner_cannot_clear_required_answers(api: AsyncClient) -> None:
    account = await register_and_verify(api)
    await onboard(api, account)
    await activate(api, account)
    headers = bearer(account)
    for endpoint, payload, field in [
        ("profile", PROFILE | {"home_country": ""}, "home_country"),
        ("languages", LANGUAGES | {"spoken_levels": {"en": "native"}}, "spoken_levels"),
        ("preferences", PREFERENCES | {"interests": []}, "interests"),
        ("preferences", PREFERENCES | {"gender": None}, "gender"),
        (
            "questions/motivation",
            {"state": "answered", "text": "", "choices": ["love"], "revision": 1},
            "text",
        ),
    ]:
        response = await api.put("/v1/me/" + endpoint, json=payload, headers=headers)
        assert response.status_code == 422
        assert field in response.json()["error"]["fields"]
    assert (await api.delete("/v1/me/questions/motivation?revision=1", headers=headers)).status_code == 422
    all_codes = [row["code"] for row in (await api.get("/v1/interests")).json()]
    saved = await api.put("/v1/me/preferences", json=PREFERENCES | {"interests": all_codes}, headers=headers)
    assert saved.status_code == 200
    assert set(saved.json()["preferences"]["interests"]) == set(all_codes)
    assert saved.json()["profile"]["home_country"] == "IE"
