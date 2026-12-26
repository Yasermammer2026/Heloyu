"""Questions about you (Phase 4.1, ACC-13/14) against the real test services.

Acceptance (docs/phase-4-status.md, 4.1 criteria 1-8): the owner reads the catalogue and their answers;
each answer saves as answered, "Not sure yet" or a draft, with tidy, bounded text and known choices;
every write names the revision it replaces, and a stale one is refused with 409 without overwriting;
removing needs the same check; readiness needs finished onboarding plus every question answered or
"Not sure yet"; frequency is shared with settings and never asked twice; answers are exported and
deleted with the account and never logged; the photo has a tier, Hidden by default.
"""

import asyncio
import io
import json
import logging
import uuid
import zipfile
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from heloyu.core.config import Settings
from heloyu.infrastructure.models import utcnow
from heloyu.modules.questions.catalogue import QUESTIONS
from heloyu.modules.questions.models import ProfileAnswer
from tests.support.accounts import bearer, register_and_verify
from tests.support.onboarding import LANGUAGES, PREFERENCES, PROFILE, onboarded
from tests.support.privacy import sweep

pytestmark = [pytest.mark.integration, pytest.mark.covers("questions", "profiles", "privacy")]

MARKER = "zq-marker-7f3a"  # searched for in the logs: raw answers must never appear there

ANSWERS: dict[str, dict[str, Any]] = {
    "about_you": {"state": "answered", "text": "Quiet at first, then I ask a lot of questions"},
    "talk_style": {"state": "answered", "choices": ["listener"]},
    "enjoy_talking": {"state": "answered", "text": "Food, old films and my grandmother's village"},
    "partner_qualities": {"state": "not_sure"},
    "motivation": {"state": "answered", "text": "Songs", "choices": ["family", "travel"]},
    "frequency": {"state": "answered", "choices": ["weekly"]},
}


async def put(
    api: AsyncClient, session: dict[str, Any], code: str, body: dict[str, Any], revision: int = 0
) -> Any:
    return await api.put(
        f"/v1/me/questions/{code}", json={**body, "revision": revision}, headers=bearer(session)
    )


async def read(api: AsyncClient, session: dict[str, Any]) -> dict[str, Any]:
    response = await api.get("/v1/me/questions", headers=bearer(session))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def answers_of(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {answer["question"]: answer for answer in body["answers"]}


async def answer_all(api: AsyncClient, session: dict[str, Any], skip: str | None = None) -> None:
    for code, body in ANSWERS.items():
        if code != skip:
            response = await put(api, session, code, body)
            assert response.status_code == 200, (code, response.text)


# --- reading and readiness ------------------------------------------------------------------------
async def test_the_catalogue_lists_six_questions_and_nobody_starts_ready(api: AsyncClient) -> None:
    session = await onboarded(api)
    body = await read(api, session)
    assert body["version"] == 1
    assert [question["code"] for question in body["questions"]] == [question.code for question in QUESTIONS]
    motivation = next(question for question in body["questions"] if question["code"] == "motivation")
    assert motivation["kind"] == "multi"
    assert motivation["max_choices"] == 3
    assert "heritage" in motivation["choices"]
    assert body["answers"] == []
    assert body["ready_for_matching"] is False


async def test_answering_everything_makes_an_active_account_ready_and_not_sure_counts(
    api: AsyncClient,
) -> None:
    session = await onboarded(api)
    await answer_all(api, session)
    assert not (await read(api, session))["ready_for_matching"]
    notice = await api.put(
        "/v1/me/ai-profile/notice",
        json={"version": "introductions-3", "enabled": True},
        headers=bearer(session),
    )
    assert notice.status_code == 200
    body = await read(api, session)
    assert body["ready_for_matching"] is True
    answers = answers_of(body)
    assert answers["partner_qualities"] == {
        "question": "partner_qualities",
        "state": "not_sure",
        "text": None,
        "choices": [],
        "revision": 1,
    }
    assert answers["motivation"]["choices"] == ["family", "travel"]
    assert answers["frequency"]["choices"] == ["weekly"]
    # The account itself is untouched: still active, everything else kept.
    me = await api.get("/v1/me", headers=bearer(session))
    assert me.json()["status"] == "active"


async def test_drafts_never_count_and_one_missing_answer_keeps_someone_not_ready(api: AsyncClient) -> None:
    session = await onboarded(api)
    notice = await api.put(
        "/v1/me/ai-profile/notice",
        json={"version": "introductions-3", "enabled": True},
        headers=bearer(session),
    )
    assert notice.status_code == 200
    await answer_all(api, session, skip="about_you")
    assert (await read(api, session))["ready_for_matching"] is False
    draft = await put(api, session, "about_you", {"state": "draft", "text": "Quiet at fi"})
    assert draft.status_code == 200
    body = await read(api, session)
    assert answers_of(body)["about_you"]["state"] == "draft"
    assert answers_of(body)["about_you"]["text"] == "Quiet at fi"  # resume exactly where they left off
    assert body["ready_for_matching"] is False
    done = await put(api, session, "about_you", ANSWERS["about_you"], revision=1)
    assert done.json()["revision"] == 2
    assert (await read(api, session))["ready_for_matching"] is True


async def test_someone_still_onboarding_can_answer_but_is_not_ready(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    for path, payload in (
        ("/v1/me/languages", LANGUAGES),
        ("/v1/me/profile", PROFILE),
        ("/v1/me/preferences", PREFERENCES),
    ):
        assert (await api.put(path, json=payload, headers=bearer(session))).status_code == 200
    await answer_all(api, session)
    assert (await read(api, session))["ready_for_matching"] is False
    # The server's onboarding steps are unchanged, so the installed preview app never meets a new one.
    onboarding = await api.get("/v1/me/onboarding", headers=bearer(session))
    assert onboarding.json()["step"] == "promise"


# --- validation -----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("code", "body", "field", "problem"),
    [
        ("about_you", {"state": "answered", "text": "   "}, "text", "required"),
        ("about_you", {"state": "answered", "text": "x" * 281}, "text", "too_long"),
        ("about_you", {"state": "answered", "text": "hi \u202eevil"}, "text", "hidden_characters"),
        (
            "about_you",
            {"state": "answered", "text": "hi", "choices": ["listener"]},
            "choices",
            "not_for_this_question",
        ),
        ("talk_style", {"state": "answered", "choices": []}, "choices", "wrong_number"),
        ("talk_style", {"state": "answered", "choices": ["listener", "talker"]}, "choices", "wrong_number"),
        ("talk_style", {"state": "answered", "choices": ["shouter"]}, "choices", "unknown_choice"),
        (
            "talk_style",
            {"state": "answered", "text": "loud", "choices": ["talker"]},
            "text",
            "not_for_this_question",
        ),
        ("talk_style", {"state": "draft", "choices": ["talker"]}, "state", "drafts_are_for_text"),
        (
            "motivation",
            {"state": "answered", "choices": ["work", "fun", "study", "family"]},
            "choices",
            "wrong_number",
        ),
        ("motivation", {"state": "not_sure"}, "state", "required"),
        ("motivation", {"state": "answered", "text": "Music"}, "choices", "wrong_number"),
        ("motivation", {"state": "answered", "choices": ["love"]}, "text", "required"),
        ("motivation", {"state": "answered", "choices": ["love"], "text": "y" * 141}, "text", "too_long"),
        ("motivation", {"state": "answered", "choices": ["work", "work"]}, "choices", "wrong_number"),
    ],
)
async def test_invalid_answers_are_refused_and_nothing_is_saved(
    api: AsyncClient, code: str, body: dict[str, Any], field: str, problem: str
) -> None:
    session = await onboarded(api)
    response = await put(api, session, code, body)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["fields"] == {field: [problem]}
    assert (await read(api, session))["answers"] == []


async def test_text_is_tidied_and_arabic_and_joiners_are_kept(api: AsyncClient) -> None:
    session = await onboarded(api)
    text = "  أحب   الحديث\nعن الطعام  ‌ و‍  "
    response = await put(api, session, "enjoy_talking", {"state": "answered", "text": text})
    assert response.status_code == 200, response.text
    assert response.json()["text"] == "أحب الحديث عن الطعام \u200c و\u200d"
    exactly = await put(api, session, "about_you", {"state": "answered", "text": "ب" * 280})
    assert exactly.status_code == 200


async def test_not_sure_is_one_tap_and_drops_anything_else_sent(api: AsyncClient) -> None:
    session = await onboarded(api)
    response = await put(
        api, session, "talk_style", {"state": "not_sure", "text": "x", "choices": ["talker"]}
    )
    assert response.status_code == 200
    assert response.json() | {"revision": 1} == {
        "question": "talk_style",
        "state": "not_sure",
        "text": None,
        "choices": [],
        "revision": 1,
    }


async def test_unknown_questions_are_not_found(api: AsyncClient) -> None:
    session = await onboarded(api)
    assert (await put(api, session, "favourite_colour", {"state": "not_sure"})).status_code == 404
    assert (await api.delete("/v1/me/questions/nope?revision=1", headers=bearer(session))).status_code == 404
    assert (await put(api, session, "Bad-Code", {"state": "not_sure"})).status_code == 422


# --- revisions and concurrency --------------------------------------------------------------------
async def test_a_stale_revision_is_refused_and_does_not_overwrite(api: AsyncClient) -> None:
    session = await onboarded(api)
    first = await put(api, session, "about_you", {"state": "answered", "text": "From the phone"})
    assert first.json()["revision"] == 1
    newer = await put(api, session, "about_you", {"state": "answered", "text": "From the tablet"}, revision=1)
    assert newer.json()["revision"] == 2
    stale = await put(api, session, "about_you", {"state": "answered", "text": "Old phone text"}, revision=1)
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "answer_changed"
    stale_first = await put(api, session, "about_you", {"state": "answered", "text": "Another first"})
    assert stale_first.status_code == 409
    assert answers_of(await read(api, session))["about_you"]["text"] == "From the tablet"


async def test_two_devices_answering_at_once_never_both_win(api: AsyncClient) -> None:
    session = await onboarded(api)
    for revision in (0, 1, 2):
        # The requests run on separate database connections; the stored revision decides.
        results = await asyncio.gather(
            *(
                put(
                    api,
                    session,
                    "about_you",
                    {"state": "answered", "text": f"device {device} r{revision}"},
                    revision,
                )
                for device in range(4)
            )
        )
        codes = sorted(result.status_code for result in results)
        assert codes == [200, 409, 409, 409], [result.text for result in results]
        winner = next(result.json() for result in results if result.status_code == 200)
        assert winner["revision"] == revision + 1
        assert answers_of(await read(api, session))["about_you"]["text"] == winner["text"]


async def test_removing_needs_the_current_revision_and_makes_someone_not_ready(api: AsyncClient) -> None:
    session = await onboarded(api)
    await answer_all(api, session)
    stale = await api.delete("/v1/me/questions/about_you?revision=7", headers=bearer(session))
    assert stale.status_code == 409
    removed = await api.delete("/v1/me/questions/about_you?revision=1", headers=bearer(session))
    assert removed.status_code == 204
    body = await read(api, session)
    assert "about_you" not in answers_of(body)
    assert body["ready_for_matching"] is False
    again = await api.delete("/v1/me/questions/about_you?revision=1", headers=bearer(session))
    assert again.status_code == 409
    # Answering again starts from revision 0.
    assert (await put(api, session, "about_you", ANSWERS["about_you"])).status_code == 200


# --- frequency is shared with settings ------------------------------------------------------------
async def test_a_frequency_set_in_settings_counts_and_is_never_asked_twice(api: AsyncClient) -> None:
    session = await onboarded(api)
    patched = await api.patch("/v1/me/settings", json={"frequency": "daily"}, headers=bearer(session))
    assert patched.status_code == 200, patched.text
    answers = answers_of(await read(api, session))
    assert answers["frequency"] == {
        "question": "frequency",
        "state": "answered",
        "text": None,
        "choices": ["daily"],
        "revision": 0,
    }
    changed = await put(api, session, "frequency", {"state": "answered", "choices": ["weekly"]})
    assert changed.status_code == 200
    settings = await api.get("/v1/me/settings", headers=bearer(session))
    assert settings.json()["frequency"] == "weekly"
    # Not sure clears the stored value, and settings say "not set".
    unsure = await put(api, session, "frequency", {"state": "not_sure"}, revision=1)
    assert unsure.status_code == 200
    assert (await api.get("/v1/me/settings", headers=bearer(session))).json()["frequency"] is None
    assert answers_of(await read(api, session))["frequency"]["state"] == "not_sure"


async def test_saving_the_rhythm_step_again_keeps_the_frequency(api: AsyncClient) -> None:
    # Regression: PUT /v1/me/preferences without `frequency` (the app never sends it) cleared it.
    session = await onboarded(api)
    await put(api, session, "frequency", {"state": "answered", "choices": ["daily"]})
    again = await api.put("/v1/me/preferences", json=PREFERENCES, headers=bearer(session))
    assert again.status_code == 200
    assert (await api.get("/v1/me/settings", headers=bearer(session))).json()["frequency"] == "daily"
    explicit = await api.put(
        "/v1/me/preferences", json={**PREFERENCES, "frequency": "weekly"}, headers=bearer(session)
    )
    assert explicit.json()["preferences"]["frequency"] == "weekly"


async def test_removing_a_frequency_set_only_in_settings(api: AsyncClient) -> None:
    session = await onboarded(api)
    assert (
        await api.delete("/v1/me/questions/frequency?revision=0", headers=bearer(session))
    ).status_code == 409
    await api.patch("/v1/me/settings", json={"frequency": "daily"}, headers=bearer(session))
    removed = await api.delete("/v1/me/questions/frequency?revision=0", headers=bearer(session))
    assert removed.status_code == 204
    assert (await api.get("/v1/me/settings", headers=bearer(session))).json()["frequency"] is None
    assert "frequency" not in answers_of(await read(api, session))


async def test_frequency_needs_the_practice_preferences_first(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    response = await put(api, session, "frequency", {"state": "answered", "choices": ["weekly"]})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "preferences_first"


# --- privacy and permissions ----------------------------------------------------------------------
async def test_answers_are_private_to_their_owner(api: AsyncClient) -> None:
    owner = await onboarded(api)
    other = await onboarded(api)
    await put(api, owner, "about_you", {"state": "answered", "text": "Only mine"})
    assert (await read(api, other))["answers"] == []
    assert (await api.get("/v1/me/questions")).status_code == 401
    assert (
        await api.put("/v1/me/questions/about_you", json={"state": "not_sure", "revision": 0})
    ).status_code == 401
    assert (await api.delete("/v1/me/questions/about_you?revision=1")).status_code == 401


async def test_raw_answers_never_reach_the_logs(api: AsyncClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    session = await onboarded(api)
    await put(api, session, "about_you", {"state": "answered", "text": f"I am {MARKER}"})
    await put(api, session, "about_you", {"state": "answered", "text": f"stale {MARKER}"}, revision=0)
    await put(api, session, "about_you", {"state": "answered", "text": f"{MARKER}" * 100}, revision=1)
    await put(api, session, "talk_style", {"state": "answered", "text": MARKER, "choices": ["talker"]})
    await put(api, session, "enjoy_talking", {"state": "draft", "text": f"{MARKER}\u202e"})
    assert MARKER not in caplog.text


async def test_answers_are_in_the_personal_data_export(api: AsyncClient) -> None:
    session = await onboarded(api)
    await answer_all(api, session)
    assert (await api.post("/v1/me/export", headers=bearer(session))).status_code == 202
    path = (await api.post("/v1/me/export/link", headers=bearer(session))).json()["path"]
    download = await api.get(path)
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        data = json.loads(archive.read("heloyu-data.json"))
    exported = {row["question"]: row for row in data["profile_answers"]}
    assert set(exported) == set(ANSWERS)
    assert exported["about_you"]["body"] == ANSWERS["about_you"]["text"]
    assert exported["partner_qualities"]["state"] == "not_sure"


async def test_a_completed_deletion_removes_the_answers(
    api: AsyncClient, engine: AsyncEngine, test_settings: Settings
) -> None:
    session = await onboarded(api)
    await answer_all(api, session)
    user_id = uuid.UUID(session["account"]["id"])
    await api.post("/v1/me/deletion", json={"confirm": True}, headers=bearer(session))
    later = utcnow() + timedelta(days=test_settings.deletion_grace_days, minutes=1)
    assert (await sweep(engine, test_settings, now=later))["deletions_completed"] >= 1
    async with AsyncSession(engine) as db:
        left = await db.scalar(
            select(func.count()).select_from(ProfileAnswer).where(ProfileAnswer.user_id == user_id)
        )
    assert left == 0


# --- the photo tier (brief §2.2) ------------------------------------------------------------------
async def test_the_photo_has_its_own_tier_hidden_by_default(api: AsyncClient) -> None:
    session = await onboarded(api)
    profile = (await api.get("/v1/me/profile", headers=bearer(session))).json()
    assert profile["photo_visibility"] == "hidden"
    assert "photo" not in {line["field"] for line in profile["lines"]}
    preview = await api.get("/v1/me/profile/preview?as=match", headers=bearer(session))
    assert preview.json()["photo_shown"] is False
    changed = await api.put(
        "/v1/me/visibility/photo", json={"visibility": "matches"}, headers=bearer(session)
    )
    assert changed.status_code in (200, 204), changed.text
    profile = (await api.get("/v1/me/profile", headers=bearer(session))).json()
    assert profile["photo_visibility"] == "matches"
    # Still nothing to show without a photo.
    assert (await api.get("/v1/me/profile/preview?as=match", headers=bearer(session))).json()[
        "photo_shown"
    ] is False


async def test_generated_wording_is_private_stable_and_limited(api: AsyncClient) -> None:
    me = await onboarded(api)
    path = "/v1/me/questions/about_you/prepare"
    headers = bearer(me)
    assert (await api.post(path, headers=headers)).status_code == 409
    ack = await api.put(
        "/v1/me/ai-profile/notice", headers=headers, json={"enabled": True, "version": "introductions-3"}
    )
    assert ack.status_code == 200
    first = (await api.post(path, headers=headers)).json()["questions"][2]
    assert first["source"] == "ai"
    assert len(set(first["starters"])) == 3
    assert (
        await put(api, me, "about_you", {"state": "answered", "text": first["starters"][0]})
    ).status_code == 422
    assert first["prompt"]
    assert (await read(api, me))["questions"][2] == first
    for n in (1, 2):
        changed = await api.post(path + "?action=swap", headers=headers)
        assert changed.json()["questions"][2]["starters"] != first["starters"]
        assert changed.json()["questions"][2]["swaps"] == n
    assert (await api.post(path + "?action=swap", headers=headers)).status_code == 409
    assert (await api.post(path + "?action=easy", headers=headers)).status_code == 200
    assert (await api.post(path + "?action=easy", headers=headers)).status_code == 409


async def test_answer_binds_displayed_prompt_and_refuses_a_later_swap(api: AsyncClient) -> None:
    me = await onboarded(api)
    headers = bearer(me)
    path = "/v1/me/questions/about_you"
    ack = await api.put(
        "/v1/me/ai-profile/notice", headers=headers, json={"enabled": True, "version": "introductions-3"}
    )
    assert ack.status_code == 200
    assert (await api.post("/v1/me/questions/frequency/prepare", headers=headers)).status_code == 422
    assert (await api.post(path + "/prepare?action=swap", headers=headers)).status_code == 409
    wording = (await api.post(path + "/prepare", headers=headers)).json()["questions"][2]
    assert (await api.post(path + "/prepare", headers=headers)).json()["questions"][2] == wording
    body = {"state": "answered", "text": "I like cooking", "revision": 0, "displayed_prompt": "Different?"}
    assert (await api.put(path, headers=headers, json=body)).status_code == 409
    body["displayed_prompt"] = wording["prompt"]
    assert (await api.put(path, headers=headers, json=body)).status_code == 200
    assert (await api.post(path + "/prepare?action=swap", headers=headers)).status_code == 409
    next_question = (await api.post("/v1/me/questions/enjoy_talking/prepare", headers=headers)).json()[
        "questions"
    ][3]
    assert "cooking" in next_question["prompt"]
    assert (await read(api, me))["questions"][2]["prompt"] == wording["prompt"]


async def test_outage_returns_stable_bank_prompt_and_swaps(
    api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from heloyu.modules.questions.smart import Context, Fake, Generated, content

    async def down(self: Fake, data: Context) -> Generated:
        raise OSError

    monkeypatch.setattr(Fake, "write", down)
    headers = bearer(await onboarded(api))
    ack = await api.put(
        "/v1/me/ai-profile/notice", headers=headers, json={"enabled": True, "version": "introductions-3"}
    )
    assert ack.status_code == 200
    seen = set()
    for action in ["show", "swap", "swap", "easy"]:
        response = await api.post(f"/v1/me/questions/about_you/prepare?action={action}", headers=headers)
        assert response.status_code == 200
        question = response.json()["questions"][2]
        assert question["source"] == "bank"
        assert question["prompt"] in content("en").bank["about_you"]
        assert question["prompt"] not in seen
        seen.add(question["prompt"])


async def test_context_allowlist(api: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from heloyu.modules.questions import smart

    me = await onboarded(api)
    headers = bearer(me)
    assert (
        await api.put(
            "/v1/me/ai-profile/notice", headers=headers, json={"enabled": True, "version": "introductions-3"}
        )
    ).status_code == 200
    for code in ("talk_style", "motivation"):
        assert (await put(api, me, code, ANSWERS[code])).status_code == 200
    seen = []
    write = smart.Fake.write

    async def capture(self: smart.Fake, data: smart.Context) -> smart.Generated:
        seen.append(data.model_dump())
        return await write(self, data)

    monkeypatch.setattr(smart.Fake, "write", capture)
    assert (await api.post("/v1/me/questions/about_you/prepare", headers=headers)).status_code == 200
    assert set(seen[0]) == {
        "goal",
        "locale",
        "target",
        "level",
        "interests",
        "previous",
        "choices",
        "variant",
        "easier",
    }
    assert seen[0]["previous"] == {"motivation": "Songs"}
    assert seen[0]["choices"] == {"talk_style": ["listener"], "motivation": ["family", "travel"]}
