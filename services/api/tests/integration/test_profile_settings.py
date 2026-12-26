"""Own profile, per-line visibility and settings against the real test services (Phase 3.6, V3 p. 27).

Acceptance: every line has a tier (defaults Home/Why/Three words = Matches, Work = Close, Age = Hidden,
University = Matches); the owner can change each; previews as a match or as close show exactly the
lines the policy allows and never Hidden ones; settings save partially, Spark is a revocable consent,
scope rules hold (Campus needs a membership, Country a home country, nothing broadens silently); only
the signed-in owner can read or change any of it.
"""

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.modules.accounts.models import ConsentRecord
from heloyu.modules.audit.models import AuditEvent
from tests.support.accounts import bearer, new_email, register_and_verify
from tests.support.oauth import browser_sign_in
from tests.support.onboarding import onboarded

pytestmark = [pytest.mark.integration, pytest.mark.covers("profiles", "accounts", "audit")]


def lines(body: dict[str, Any]) -> dict[str, tuple[str | None, str]]:
    return {line["field"]: (line["value"], line["visibility"]) for line in body["lines"]}


# --- profile and visibility -----------------------------------------------------------------------
async def test_the_owner_sees_every_line_with_default_visibility(api: AsyncClient) -> None:
    session = await onboarded(api, retain_answers=True, date_of_birth="1997-03-05")
    response = await api.get("/v1/me/profile", headers=bearer(session))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["display_name"] == "Lina"
    assert body["active_language"]["code"] == "ar"
    today = date.today()
    age = today.year - 1997 - ((today.month, today.day) < (3, 5))
    assert lines(body) == {
        "home_country": ("IE", "hidden"),
        "home_region": ("Galway, Ireland", "matches"),
        "days": ("Nurse, night shifts", "close"),
        "reason": ("My grandmother's songs", "matches"),
        "age": (str(age), "hidden"),
        "three_words": ("curious · warm · stubborn", "matches"),
        "university": (None, "matches"),
    }
    assert [line["field"] for line in body["lines"]] == [
        "home_country",
        "home_region",
        "days",
        "reason",
        "age",
        "three_words",
        "university",
    ]  # V3 p. 27 order
    assert "gender" not in response.text  # never a profile line


async def test_previews_show_exactly_what_each_relationship_may_read(api: AsyncClient) -> None:
    session = await onboarded(api, retain_answers=True)
    as_match = (
        await api.get("/v1/me/profile/preview", params={"as": "match"}, headers=bearer(session))
    ).json()
    assert as_match["display_name"] == "Lina"
    assert set(lines(as_match)) == {
        "home_region",
        "reason",
        "three_words",
    }  # no Work (Close), no Age (Hidden)
    as_close = (
        await api.get("/v1/me/profile/preview", params={"as": "close"}, headers=bearer(session))
    ).json()
    assert set(lines(as_close)) == {"home_region", "days", "reason", "three_words"}
    assert "age" not in lines(as_close)

    # Changing a line moves it between previews at once.
    changed = await api.put(
        "/v1/me/visibility/home_region", json={"visibility": "hidden"}, headers=bearer(session)
    )
    assert changed.status_code == 200
    assert lines(changed.json())["home_region"][1] == "hidden"
    await api.put("/v1/me/visibility/age", json={"visibility": "close"}, headers=bearer(session))
    await api.put("/v1/me/visibility/age", json={"visibility": "matches"}, headers=bearer(session))  # changed
    as_match = (
        await api.get("/v1/me/profile/preview", params={"as": "match"}, headers=bearer(session))
    ).json()
    assert set(lines(as_match)) == {"age", "reason", "three_words"}
    as_close = (
        await api.get("/v1/me/profile/preview", params={"as": "close"}, headers=bearer(session))
    ).json()
    assert "home_region" not in lines(as_close)


async def test_empty_lines_never_appear_in_previews(api: AsyncClient) -> None:
    session = await onboarded(api)
    await api.put(
        "/v1/me/profile", json={"display_name": "Lina", "home_country": "IE"}, headers=bearer(session)
    )  # clears the rest
    preview = (
        await api.get("/v1/me/profile/preview", params={"as": "close"}, headers=bearer(session))
    ).json()
    assert preview["lines"] == []


async def test_visibility_input_is_checked(api: AsyncClient) -> None:
    session = await onboarded(api)
    unknown = await api.put(
        "/v1/me/visibility/gender", json={"visibility": "matches"}, headers=bearer(session)
    )
    assert (unknown.status_code, unknown.json()["error"]["code"]) == (404, "unknown_field")
    bad_tier = await api.put(
        "/v1/me/visibility/age", json={"visibility": "everyone"}, headers=bearer(session)
    )
    assert bad_tier.status_code == 422
    bad_viewer = await api.get("/v1/me/profile/preview", params={"as": "stranger"}, headers=bearer(session))
    assert bad_viewer.status_code == 422
    extra = await api.put(
        "/v1/me/visibility/age", json={"visibility": "close", "who": "all"}, headers=bearer(session)
    )
    assert extra.status_code == 422


async def test_visibility_is_per_person(api: AsyncClient) -> None:
    first, second = await onboarded(api), await onboarded(api)
    await api.put("/v1/me/visibility/days", json={"visibility": "hidden"}, headers=bearer(first))
    other = (await api.get("/v1/me/profile", headers=bearer(second))).json()
    assert lines(other)["days"][1] == "close"


# --- settings -------------------------------------------------------------------------------------
async def test_settings_start_from_v3_defaults_and_save_partially(api: AsyncClient) -> None:
    session = await onboarded(api)
    defaults = (await api.get("/v1/me/settings", headers=bearer(session))).json()
    assert defaults == {
        "matching_paused": False,
        "spark": False,
        "quiet_hours": {"enabled": True, "start": "22:00", "end": "08:00"},
        "larger_text": False,
        "share_local_time": False,
        "notifications": {
            "partner_messages": True,
            "circle_replies": True,
            "gathering_reminders": True,
            "reading_nudges": False,
            "new_introductions": True,
        },
        "frequency": None,
        "scope": "world",
        "home_country": "IE",
    }
    changed = await api.patch(
        "/v1/me/settings",
        json={"matching_paused": True, "quiet_hours": {"enabled": True, "start": "23:30", "end": "07:00"}},
        headers=bearer(session),
    )
    assert changed.status_code == 200, changed.text
    body = changed.json()
    assert body["matching_paused"] is True
    assert body["quiet_hours"] == {"enabled": True, "start": "23:30", "end": "07:00"}
    assert body["larger_text"] is False  # untouched
    again = (await api.get("/v1/me/settings", headers=bearer(session))).json()
    assert again == body

    quiet = {
        "partner_messages": False,
        "circle_replies": True,
        "gathering_reminders": False,
        "reading_nudges": True,
        "new_introductions": True,
    }
    notified = await api.patch("/v1/me/settings", json={"notifications": quiet}, headers=bearer(session))
    assert notified.json()["notifications"] == quiet
    assert notified.json()["matching_paused"] is True  # untouched
    partial = await api.patch(
        "/v1/me/settings", json={"notifications": {"reading_nudges": True}}, headers=bearer(session)
    )
    assert partial.status_code == 422  # all five are sent together


async def test_spark_is_a_revocable_consent(api: AsyncClient, engine: AsyncEngine) -> None:
    session = await onboarded(api)
    user_id = uuid.UUID(session["account"]["id"])
    on = await api.patch("/v1/me/settings", json={"spark": True}, headers=bearer(session))
    assert on.json()["spark"] is True
    again = await api.patch("/v1/me/settings", json={"spark": True}, headers=bearer(session))
    assert again.json()["spark"] is True  # no second consent record
    off = await api.patch("/v1/me/settings", json={"spark": False}, headers=bearer(session))
    assert off.json()["spark"] is False
    same = await api.patch("/v1/me/settings", json={"spark": False}, headers=bearer(session))
    assert same.json()["spark"] is False
    async with AsyncSession(engine) as check:
        records = (
            await check.scalars(
                select(ConsentRecord).where(
                    ConsentRecord.user_id == user_id, ConsentRecord.kind == "ai_assist"
                )
            )
        ).all()
        actions = (await check.scalars(select(AuditEvent.action).where(AuditEvent.actor_id == user_id))).all()
    assert [(record.source, record.revoked_at is not None) for record in records] == [("settings", True)]
    assert {"consent.ai_assist_granted", "consent.ai_assist_revoked"} <= set(actions)


async def test_spark_turns_on_again_after_the_clock_stepped_back(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    """Regression: a new consent stamped a moment "before" the withdrawn one (WSL2 steps the clock back)
    still counts, and withdrawing it never fails on the order of the clock readings."""
    session = await onboarded(api)
    user_id = uuid.UUID(session["account"]["id"])
    assert (
        await api.patch("/v1/me/settings", json={"spark": True}, headers=bearer(session))
    ).status_code == 200
    assert (
        await api.patch("/v1/me/settings", json={"spark": False}, headers=bearer(session))
    ).status_code == 200
    async with AsyncSession(engine) as db:  # as if both were stamped while the clock read 5 s later
        await db.execute(
            update(ConsentRecord)
            .where(ConsentRecord.user_id == user_id, ConsentRecord.kind == "ai_assist")
            .values(
                granted_at=func.now() + timedelta(seconds=5), revoked_at=func.now() + timedelta(seconds=6)
            )
        )
        await db.commit()
    on = await api.patch("/v1/me/settings", json={"spark": True}, headers=bearer(session))
    assert on.json()["spark"] is True
    async with AsyncSession(engine) as db:  # the new one is stamped "before" the old: withdraw must not fail
        await db.execute(
            update(ConsentRecord)
            .where(ConsentRecord.user_id == user_id, ConsentRecord.revoked_at.is_(None))
            .values(granted_at=func.now() + timedelta(seconds=5))
        )
        await db.commit()
    off = await api.patch("/v1/me/settings", json={"spark": False}, headers=bearer(session))
    assert off.status_code == 200, off.text
    assert off.json()["spark"] is False


async def test_scope_frequency_and_home_country_follow_the_rules(api: AsyncClient) -> None:
    session = await onboarded(api)
    campus = await api.patch("/v1/me/settings", json={"scope": "campus"}, headers=bearer(session))
    assert (campus.status_code, campus.json()["error"]["code"]) == (409, "campus_needs_membership")
    country = await api.patch("/v1/me/settings", json={"scope": "country"}, headers=bearer(session))
    assert country.json()["home_country"] == "IE"
    both = await api.patch(
        "/v1/me/settings",
        json={"scope": "country", "home_country": "ie", "frequency": "weekly"},
        headers=bearer(session),
    )
    assert both.status_code == 200, both.text
    assert (both.json()["scope"], both.json()["home_country"], both.json()["frequency"]) == (
        "country",
        "IE",
        "weekly",
    )
    moved = await api.patch("/v1/me/settings", json={"home_country": "EG"}, headers=bearer(session))
    assert (moved.json()["scope"], moved.json()["home_country"]) == ("country", "EG")
    unknown = await api.patch("/v1/me/settings", json={"home_country": "XX"}, headers=bearer(session))
    assert unknown.json()["error"]["fields"] == {"home_country": ["unknown_country"]}
    bad_time = await api.patch(
        "/v1/me/settings",
        json={"quiet_hours": {"enabled": True, "start": "25:00", "end": "07:00"}},
        headers=bearer(session),
    )
    assert bad_time.status_code == 422
    empty = await api.patch(
        "/v1/me/settings",
        json={"quiet_hours": {"enabled": True, "start": "07:00", "end": "07:00"}},
        headers=bearer(session),
    )
    assert empty.json()["error"]["fields"] == {"quiet_hours": ["empty_range"]}
    unknown_field = await api.patch("/v1/me/settings", json={"theme": "dark"}, headers=bearer(session))
    assert unknown_field.status_code == 422


async def test_rhythm_settings_need_finished_onboarding(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    response = await api.patch("/v1/me/settings", json={"frequency": "daily"}, headers=bearer(session))
    assert (response.status_code, response.json()["error"]["code"]) == (409, "onboarding_incomplete")
    # App-only settings work at any point.
    assert (
        await api.patch("/v1/me/settings", json={"larger_text": True}, headers=bearer(session))
    ).status_code == 200


# --- who may --------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/v1/me/profile", None),
        ("PUT", "/v1/me/visibility/age", {"visibility": "close"}),
        ("GET", "/v1/me/profile/preview?as=match", None),
        ("GET", "/v1/me/settings", None),
        ("PATCH", "/v1/me/settings", {"larger_text": True}),
    ],
)
async def test_profile_and_settings_need_an_eligible_signed_in_account(
    api: AsyncClient, method: str, path: str, body: dict[str, Any] | None
) -> None:
    assert (await api.request(method, path, json=body)).status_code == 401
    result = await browser_sign_in(
        api, {"sub": f"mock-{uuid.uuid4()}", "email": new_email("pending"), "email_verified": True}
    )
    exchanged = await api.post(
        "/v1/auth/oauth/exchange",
        json={"auth_code": result.code, "code_verifier": result.verifier, "language": "en"},
    )
    refused = await api.request(method, path, json=body, headers=bearer(exchanged.json()))
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "eligibility_required")
