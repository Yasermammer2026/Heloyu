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
    "reason": "My grandmother's songs",
    "three_words": "curious · warm · stubborn",
}
PREFERENCES = {
    "interests": ["food"],
    "modes": ["text"],
    "formats": ["partner"],
    "usually_free": [],
    "comfortable_with": "anyone",
    "scope": "world",
    "timezone": "Europe/Dublin",
}


async def onboarded(api: AsyncClient, **overrides: Any) -> dict[str, Any]:
    session = await register_and_verify(api, **overrides)
    for path, body in (
        ("/v1/me/languages", LANGUAGES),
        ("/v1/me/profile", PROFILE),
        ("/v1/me/preferences", PREFERENCES),
    ):
        assert (await api.put(path, json=body, headers=bearer(session))).status_code == 200
    done = await api.post(
        "/v1/me/onboarding/complete",
        json={"adult_attestation": True, "community_rules_version": LEGAL, "spark": False},
        headers=bearer(session),
    )
    assert done.status_code == 200, done.text
    return session
