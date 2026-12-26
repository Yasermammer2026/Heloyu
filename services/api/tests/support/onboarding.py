"""A fully onboarded test account (V3 pp. 4-7), for tests of what comes after onboarding."""

from typing import Any

from httpx import AsyncClient

from tests.support.accounts import LEGAL, bearer, register_and_verify

LANGUAGES = {
    "targets": [{"code": "ar", "level": "b1"}],
    "active": "ar",
    "spoken": ["en"],
    "spoken_levels": {"en": "native"},
}
PROFILE = {
    "display_name": "Lina",
    "home_region": "Galway, Ireland",
    "days": "Nurse, night shifts",
    "home_country": "IE",
    "three_words": "curious · warm · stubborn",
}
PREFERENCES = {
    "interests": ["food"],
    "gender": "prefer_not",
    "modes": ["text"],
    "formats": ["partner"],
    "usually_free": [],
    "comfortable_with": "anyone",
    "scope": "world",
    "timezone": "Europe/Dublin",
}


async def onboarded(api: AsyncClient, *, retain_answers: bool = False, **overrides: Any) -> dict[str, Any]:
    session = await register_and_verify(api, **overrides)
    for path, body in (
        ("/v1/me/languages", LANGUAGES),
        ("/v1/me/profile", PROFILE),
        ("/v1/me/preferences", PREFERENCES),
    ):
        assert (await api.put(path, json=body, headers=bearer(session))).status_code == 200
    await activate(api, session)
    if retain_answers:
        return session
    # Post-onboarding tests begin with an owner who stopped and erased the answers.
    stopped = await api.put(
        "/v1/me/ai-profile/notice",
        headers=bearer(session),
        json={"version": "introductions-3", "enabled": False, "delete_answers": True},
    )
    assert stopped.status_code == 200
    return session


AGREEMENT = {"community_rules_version": LEGAL, "notice_version": "introductions-3"}


async def activate(api: AsyncClient, session: dict[str, Any]) -> None:
    headers = bearer(session)
    agreed = await api.post("/v1/me/onboarding/agree", json=AGREEMENT, headers=headers)
    assert agreed.status_code == 200
    assert agreed.json()["step"] == "questions"
    for q in (await api.get("/v1/me/questions", headers=headers)).json()["questions"]:
        saved = await api.put(
            "/v1/me/questions/" + q["code"],
            json=(
                {"state": "answered", "choices": ["love"], "text": "My grandmother's songs", "revision": 0}
                if q["code"] == "motivation"
                else {"state": "not_sure", "revision": 0}
            ),
            headers=headers,
        )
        assert saved.status_code == 200
    done = await api.post("/v1/me/onboarding/complete", headers=headers)
    assert done.status_code == 200
    assert done.json()["status"] == "active"
