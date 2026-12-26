"""Language catalogue and waiting lists against the real test PostgreSQL and Redis (Phase 3.3).

Acceptance: the catalogue is searchable by any name in English, Arabic or the language's own script;
dialects hang off their language; statuses for interface, matching and AI are separate; the catalogue
is not limited in code or schema; joining a waiting list records contact permission, and leaving
withdraws it; people only ever see and change their own waiting lists.
"""

import asyncio
import os
import subprocess
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from heloyu.core.config import get_settings
from heloyu.core.errors import AppError
from heloyu.modules.accounts.models import AccountStatus, ConsentRecord, User
from heloyu.modules.languages import service as catalogue
from heloyu.modules.languages.models import Language, LanguageName, WaitlistEntry
from heloyu.modules.languages.schemas import WaitlistIn
from heloyu.modules.languages.search import search_key
from tests.support.accounts import bearer, register_and_verify
from tests.support.safety import guard_postgres

pytestmark = [pytest.mark.integration, pytest.mark.covers("languages", "accounts", "profiles")]

DIALECTS = {"arz", "apc", "afb", "acm", "ary", "arq", "aeb", "ayl", "apd"}
JOIN = {"level": "b1", "scope": "world", "contact_consent": True}


async def codes(api: AsyncClient, q: str, locale: str = "en") -> list[str]:
    response = await api.get("/v1/languages", params={"q": q, "locale": locale})
    assert response.status_code == 200, response.text
    return [item["code"] for item in response.json()["items"]]


# --- catalogue -----------------------------------------------------------------------------------
async def test_catalogue_lists_in_its_own_order_and_pages_through_everything(api: AsyncClient) -> None:
    first = (await api.get("/v1/languages", params={"limit": 7})).json()
    assert [item["code"] for item in first["items"]] == ["en", "ar", "arz", "es", "fr", "de", "ru"]
    assert first["next_offset"] == 7

    seen: list[str] = []
    offset: int | None = 0
    while offset is not None:
        page = (await api.get("/v1/languages", params={"limit": 20, "offset": offset})).json()
        seen += [item["code"] for item in page["items"]]
        offset = page["next_offset"]
    assert len(seen) == len(set(seen)) == 50
    assert set(seen) >= DIALECTS


async def test_language_fields_keep_interface_matching_and_ai_apart(api: AsyncClient) -> None:
    items = {
        item["code"]: item for item in (await api.get("/v1/languages", params={"limit": 100})).json()["items"]
    }
    assert {code for code, item in items.items() if item["matching_status"] == "open"} == {"en", "ar"}
    assert {code for code, item in items.items() if item["ui_localized"]} == {"en", "ar"}
    assert not any(item["ai_supported"] for item in items.values())
    assert items["ar"] | {"matching_status": None} == {
        "code": "ar",
        "name": "Arabic",
        "native_name": "عربي",
        "script": "Arab",
        "direction": "rtl",
        "parent_code": None,
        "matching_status": None,
        "ui_localized": True,
        "ai_supported": False,
        "level_scale": "cefr",
    }
    assert items["arz"]["parent_code"] == "ar"
    assert items["arz"]["matching_status"] == "waitlist"
    assert items["he"]["direction"] == "rtl"


@pytest.mark.parametrize(
    ("query", "locale", "expected_first"),
    [
        ("span", "en", "es"),
        ("espanol", "en", "es"),
        ("ESPAÑOL", "en", "es"),
        ("الاسبانيه", "ar", "es"),
        ("Farsi", "en", "fa"),
        ("Masri", "en", "arz"),
        ("مصري", "ar", "arz"),
        ("Русский", "en", "ru"),
        ("日本", "en", "ja"),
        ("한국어", "ar", "ko"),
        ("Darija", "en", "ary"),
        ("Mandarin", "en", "zh"),
        ("  irish ", "en", "ga"),
    ],
)
async def test_search_finds_any_name_in_any_script(
    api: AsyncClient, query: str, locale: str, expected_first: str
) -> None:
    assert (await codes(api, query, locale))[0] == expected_first


async def test_searching_a_language_also_finds_its_dialects_after_it(api: AsyncClient) -> None:
    english = await codes(api, "Arabic")
    assert english[0] == "ar"
    assert set(english) >= DIALECTS
    arabic = await api.get("/v1/languages", params={"q": "عربي", "locale": "ar"})
    first = arabic.json()["items"][0]
    assert (first["code"], first["name"], first["native_name"]) == ("ar", "العربية", "عربي")
    assert {item["code"] for item in arabic.json()["items"]} >= DIALECTS


async def test_names_follow_the_requested_locale(api: AsyncClient) -> None:
    english = (await api.get("/v1/languages", params={"q": "de"})).json()["items"]
    arabic = (await api.get("/v1/languages", params={"q": "de", "locale": "ar"})).json()["items"]
    assert next(item for item in english if item["code"] == "de")["name"] == "German"
    assert next(item for item in arabic if item["code"] == "de")["name"] == "الألمانية"


@pytest.mark.parametrize("query", ["%", "_", "\\", "zzzz", "Klingon"])
async def test_wildcards_and_unknown_names_find_nothing(api: AsyncClient, query: str) -> None:
    response = await api.get("/v1/languages", params={"q": query})
    assert response.json() == {"items": [], "next_offset": None}


@pytest.mark.parametrize(
    "params",
    [{"locale": "fr"}, {"limit": 0}, {"limit": 101}, {"offset": -1}, {"q": "x" * 101}],
)
async def test_bad_search_parameters_are_refused(api: AsyncClient, params: dict[str, Any]) -> None:
    response = await api.get("/v1/languages", params=params)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


async def test_language_detail_lists_dialects_and_ignores_letter_case(api: AsyncClient) -> None:
    arabic = await api.get("/v1/languages/AR", params={"locale": "ar"})
    assert arabic.status_code == 200
    body = arabic.json()
    assert (body["code"], body["name"]) == ("ar", "العربية")
    assert {dialect["code"] for dialect in body["dialects"]} == DIALECTS
    assert all(dialect["parent_code"] == "ar" for dialect in body["dialects"])
    egyptian = (await api.get("/v1/languages/arz")).json()
    assert (egyptian["parent_code"], egyptian["dialects"]) == ("ar", [])


@pytest.mark.parametrize("code", ["xx", "klingon", "e%"])
async def test_unknown_language_is_404(api: AsyncClient, code: str) -> None:
    response = await api.get(f"/v1/languages/{code}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_catalogue_reads_are_rate_limited_per_address(api: AsyncClient) -> None:
    statuses = [(await api.get("/v1/languages/en")).status_code for _ in range(121)]
    assert statuses[:120] == [200] * 120
    limited = await api.get("/v1/languages", params={"q": "en"})
    assert statuses[120] == limited.status_code == 429
    assert int(limited.headers["Retry-After"]) > 0


# --- catalogue as configuration (service level, rolled back) --------------------------------------
async def add_language(session: AsyncSession, code: str, names: dict[str, str], **fields: Any) -> Language:
    language = Language(
        code=code,
        script="Latn",
        direction="ltr",
        native_name=names.get(code, code),
        matching_status=fields.pop("matching_status", "waitlist"),
        sort_order=5,
        **fields,
    )
    session.add(language)
    await session.flush()
    for locale, name in names.items():
        session.add(
            LanguageName(
                language_id=language.id,
                locale=locale,
                name=name,
                search_key=search_key(name),
                is_primary=True,
            )
        )
    await session.flush()
    return language


async def test_new_languages_need_no_code_change_and_fall_back_to_english_names(
    db_session: AsyncSession,
) -> None:
    await add_language(db_session, "eo", {"en": "Esperanto", "eo": "Esperanto"})
    await add_language(db_session, "tok", {"tok": "toki pona"})
    items, _ = await catalogue.search(db_session, "esperanto", "ar", 10, 0)
    assert [(item.code, item.name) for item in items] == [("eo", "Esperanto")]
    items, _ = await catalogue.search(db_session, "toki", "ar", 10, 0)
    assert [(item.code, item.name) for item in items] == [("tok", "toki pona")]
    total = await db_session.scalar(select(func.count()).select_from(Language))
    everything, next_offset = await catalogue.search(db_session, "", "en", 100, 0)
    assert len(everything) == total == 52
    assert next_offset is None


async def test_unlisted_languages_disappear_from_search_and_detail(db_session: AsyncSession) -> None:
    somali = await catalogue.find(db_session, "so")
    somali.listed = False
    await db_session.flush()
    items, _ = await catalogue.search(db_session, "somali", "en", 10, 0)
    assert items == []
    with pytest.raises(AppError) as error:
        await catalogue.detail(db_session, "so", "en")
    assert error.value.status_code == 404


async def test_seeded_names_are_complete(db_session: AsyncSession) -> None:
    languages = list(await db_session.scalars(select(Language)))
    primaries = {
        (row.language_id, row.locale)
        for row in await db_session.scalars(select(LanguageName).where(LanguageName.is_primary))
    }
    for language in languages:
        for locale in {"en", "ar", language.code}:
            assert (language.id, locale) in primaries, f"{language.code} has no primary {locale} name"
    keys = (await db_session.execute(select(LanguageName.name, LanguageName.search_key))).all()
    assert all(key == search_key(name) for name, key in keys), "search keys out of date"


# --- waiting lists --------------------------------------------------------------------------------
async def test_joining_records_permission_updating_keeps_it_and_leaving_withdraws_it(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await register_and_verify(api)
    headers = bearer(session)
    joined = await api.put(
        "/v1/me/waitlists/es/partner", json=JOIN | {"offered_language": "AR"}, headers=headers
    )
    assert joined.status_code == 201, joined.text
    body = joined.json()
    assert (body["language"]["code"], body["offered_language"]["code"]) == ("es", "ar")
    assert (body["format"], body["level"], body["scope"]) == ("partner", "b1", "world")

    updated = await api.put("/v1/me/waitlists/es/partner", json=JOIN | {"level": "b2"}, headers=headers)
    assert updated.status_code == 200
    assert (updated.json()["level"], updated.json()["offered_language"]) == ("b2", None)
    circle = await api.put("/v1/me/waitlists/es/circle", json=JOIN, headers=headers)
    assert circle.status_code == 201

    listed = (await api.get("/v1/me/waitlists", headers=headers)).json()
    assert [(entry["language"]["code"], entry["format"], entry["level"]) for entry in listed] == [
        ("es", "partner", "b2"),
        ("es", "circle", "b1"),
    ]

    user_id = uuid.UUID(session["account"]["id"])

    async def consents() -> list[tuple[str, bool]]:
        async with AsyncSession(engine) as check:
            rows = await check.scalars(
                select(ConsentRecord)
                .where(ConsentRecord.user_id == user_id, ConsentRecord.kind == "waitlist_contact")
                .order_by(ConsentRecord.granted_at)
            )
            return [(row.source, row.revoked_at is None) for row in rows]

    assert await consents() == [("waitlist", True), ("waitlist", True)]
    left = await api.delete("/v1/me/waitlists/es/partner", headers=headers)
    assert left.status_code == 204
    assert sorted(await consents()) == [("waitlist", False), ("waitlist", True)]
    again = await api.delete("/v1/me/waitlists/es/partner", headers=headers)
    assert again.status_code == 204
    remaining = (await api.get("/v1/me/waitlists", headers=headers)).json()
    assert [(entry["language"]["code"], entry["format"]) for entry in remaining] == [("es", "circle")]


async def test_leaving_after_the_clock_stepped_back_still_withdraws_the_permission(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    """Regression (flaky in parallel runs): WSL2 steps the wall clock back by up to a second, so "now" at
    leaving can be before the moment the permission was granted. Withdrawing never fails on that."""
    session = await register_and_verify(api)
    headers = bearer(session)
    assert (await api.put("/v1/me/waitlists/es/partner", json=JOIN, headers=headers)).status_code == 201
    user_id = uuid.UUID(session["account"]["id"])
    async with AsyncSession(engine) as db:  # as if granted when the clock read 5 s later
        await db.execute(
            update(ConsentRecord)
            .where(ConsentRecord.user_id == user_id, ConsentRecord.kind == "waitlist_contact")
            .values(granted_at=func.now() + timedelta(seconds=5))
        )
        await db.commit()
    left = await api.delete("/v1/me/waitlists/es/partner", headers=headers)
    assert left.status_code == 204, left.text
    async with AsyncSession(engine) as db:
        record = await db.scalar(
            select(ConsentRecord).where(
                ConsentRecord.user_id == user_id, ConsentRecord.kind == "waitlist_contact"
            )
        )
        assert record is not None
        assert record.revoked_at is not None
        assert record.revoked_at >= record.granted_at


async def test_waitlists_are_listed_in_catalogue_order_whatever_the_join_order(api: AsyncClient) -> None:
    # Regression: the list was ordered by creation time, which flipped when the host clock was adjusted.
    session = await register_and_verify(api)
    headers = bearer(session)
    for code, format_ in (("fr", "circle"), ("es", "circle"), ("fr", "partner"), ("es", "partner")):
        body = {"level": "a2", "contact_consent": True}
        joined = await api.put(f"/v1/me/waitlists/{code}/{format_}", json=body, headers=headers)
        assert joined.status_code == 201, joined.text
    listed = (await api.get("/v1/me/waitlists", headers=headers)).json()
    assert [(entry["language"]["code"], entry["format"]) for entry in listed] == [
        ("es", "partner"),
        ("es", "circle"),
        ("fr", "partner"),
        ("fr", "circle"),
    ]


async def test_waitlists_are_arabic_for_arabic_accounts(api: AsyncClient) -> None:
    session = await register_and_verify(api, language="ar")
    await api.put("/v1/me/waitlists/arz/partner", json=JOIN, headers=bearer(session))
    listed = (await api.get("/v1/me/waitlists", headers=bearer(session))).json()
    assert listed[0]["language"]["name"] == "العربية المصرية"


@pytest.mark.parametrize(
    ("code", "body", "status", "error"),
    [
        ("en", JOIN, 409, "language_open"),
        ("ar", JOIN, 409, "language_open"),
        ("fr", JOIN | {"scope": "campus"}, 409, "campus_needs_membership"),
        ("xx", JOIN, 404, "not_found"),
        ("fr", JOIN | {"offered_language": "fr"}, 422, "validation_failed"),
        ("fr", JOIN | {"offered_language": "xx"}, 422, "validation_failed"),
        ("fr", JOIN | {"contact_consent": False}, 422, "validation_failed"),
        ("fr", {"level": "b1", "scope": "world"}, 422, "validation_failed"),
        ("fr", JOIN | {"level": "fluent"}, 422, "validation_failed"),
        ("fr", JOIN | {"scope": "street"}, 422, "validation_failed"),
    ],
)
async def test_waitlist_refusals(
    api: AsyncClient, code: str, body: dict[str, Any], status: int, error: str
) -> None:
    session = await register_and_verify(api)
    response = await api.put(f"/v1/me/waitlists/{code}/partner", json=body, headers=bearer(session))
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == error
    assert (await api.get("/v1/me/waitlists", headers=bearer(session))).json() == []


async def test_offered_language_problems_are_named(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    same = await api.put(
        "/v1/me/waitlists/fr/partner", json=JOIN | {"offered_language": "FR"}, headers=bearer(session)
    )
    unknown = await api.put(
        "/v1/me/waitlists/fr/partner", json=JOIN | {"offered_language": "xx"}, headers=bearer(session)
    )
    assert same.json()["error"]["fields"] == {"offered_language": ["same_as_language"]}
    assert unknown.json()["error"]["fields"] == {"offered_language": ["unknown_language"]}


async def test_unknown_format_is_refused(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    response = await api.put("/v1/me/waitlists/fr/club", json=JOIN, headers=bearer(session))
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/v1/me/waitlists"),
        ("PUT", "/v1/me/waitlists/fr/partner"),
        ("DELETE", "/v1/me/waitlists/fr/partner"),
    ],
)
async def test_waitlists_need_a_signed_in_account(api: AsyncClient, method: str, path: str) -> None:
    response = await api.request(method, path, json=JOIN if method == "PUT" else None)
    assert response.status_code == 401


async def test_people_only_see_and_change_their_own_waitlists(api: AsyncClient) -> None:
    alice, bob = await register_and_verify(api), await register_and_verify(api)
    await api.put("/v1/me/waitlists/de/partner", json=JOIN, headers=bearer(alice))
    assert (await api.get("/v1/me/waitlists", headers=bearer(bob))).json() == []
    assert (await api.delete("/v1/me/waitlists/de/partner", headers=bearer(bob))).status_code == 204
    alices = (await api.get("/v1/me/waitlists", headers=bearer(alice))).json()
    assert [entry["language"]["code"] for entry in alices] == ["de"]


async def test_simultaneous_joins_leave_one_entry_and_one_permission(
    api: AsyncClient, engine: AsyncEngine
) -> None:
    session = await register_and_verify(api)
    responses = await asyncio.gather(
        *(api.put("/v1/me/waitlists/ru/partner", json=JOIN, headers=bearer(session)) for _ in range(4))
    )
    assert {response.status_code for response in responses} <= {200, 201}
    user_id = uuid.UUID(session["account"]["id"])
    async with AsyncSession(engine) as check:
        entries = await check.scalar(
            select(func.count()).select_from(WaitlistEntry).where(WaitlistEntry.user_id == user_id)
        )
        active = await check.scalar(
            select(func.count())
            .select_from(ConsentRecord)
            .where(ConsentRecord.user_id == user_id, ConsentRecord.kind == "waitlist_contact")
        )
    assert (entries, active) == (1, 1)


async def test_waitlist_changes_are_rate_limited(api: AsyncClient) -> None:
    session = await register_and_verify(api)
    statuses = [
        (await api.put("/v1/me/waitlists/it/partner", json=JOIN, headers=bearer(session))).status_code
        for _ in range(31)
    ]
    assert statuses[:30] == [201] + [200] * 29
    assert statuses[30] == 429


async def eligible_user(session: AsyncSession) -> User:
    user = User(auth_subject=uuid.uuid4(), status=AccountStatus.ONBOARDING, date_of_birth=date(1990, 1, 1))
    session.add(user)
    await session.flush()
    return user


async def test_closed_languages_have_no_waitlist(db_session: AsyncSession) -> None:
    await add_language(db_session, "eo", {"en": "Esperanto"}, matching_status="closed")
    user = await eligible_user(db_session)
    with pytest.raises(AppError) as error:
        await catalogue.join_waitlist(db_session, user, "eo", "partner", WaitlistIn.model_validate(JOIN))
    assert (error.value.status_code, error.value.code) == (409, "waitlist_closed")


async def test_deleting_an_account_removes_its_waitlists(db_session: AsyncSession) -> None:
    user = await eligible_user(db_session)
    await catalogue.join_waitlist(db_session, user, "pt", "partner", WaitlistIn.model_validate(JOIN))
    await db_session.delete(user)
    await db_session.flush()
    remaining = await db_session.scalar(
        select(func.count()).select_from(WaitlistEntry).where(WaitlistEntry.user_id == user.id)
    )
    assert remaining == 0


async def test_a_waitlisted_language_cannot_be_deleted(db_session: AsyncSession) -> None:
    from sqlalchemy.exc import IntegrityError

    user = await eligible_user(db_session)
    await catalogue.join_waitlist(db_session, user, "nl", "partner", WaitlistIn.model_validate(JOIN))
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            await db_session.execute(text("DELETE FROM languages WHERE code = 'nl'"))


# --- migrations ----------------------------------------------------------------------------------
def test_every_migration_downgrades_and_upgrades_again() -> None:
    """Round trip on a scratch `_test` database on the test server, never the shared test database."""
    base = make_url(str(get_settings().database_url))
    scratch = base.set(database="heloyu_migrations_test")
    guard_postgres(scratch.render_as_string(hide_password=False))

    async def admin(statement: str) -> None:
        engine = create_async_engine(base, isolation_level="AUTOCOMMIT")
        try:
            async with engine.connect() as connection:
                await connection.execute(text(statement))
        finally:
            await engine.dispose()

    asyncio.run(admin("DROP DATABASE IF EXISTS heloyu_migrations_test WITH (FORCE)"))
    asyncio.run(admin("CREATE DATABASE heloyu_migrations_test"))
    env = os.environ | {"DATABASE_URL": scratch.render_as_string(hide_password=False)}
    try:
        for step in (["upgrade", "head"], ["downgrade", "base"], ["upgrade", "head"]):
            result = subprocess.run(  # noqa: S603 - fixed argv: this interpreter running alembic
                [sys.executable, "-m", "alembic", *step], env=env, capture_output=True, text=True, check=False
            )
            assert result.returncode == 0, f"alembic {' '.join(step)} failed:\n{result.stderr[-2000:]}"
    finally:
        asyncio.run(admin("DROP DATABASE IF EXISTS heloyu_migrations_test WITH (FORCE)"))


async def test_a_lost_join_race_is_retried_once_then_reported(
    api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.exc import IntegrityError

    real_join = catalogue.join_waitlist
    attempts: list[int] = []

    async def racing(*args: Any, fail_times: int) -> Any:
        attempts.append(1)
        if len(attempts) <= fail_times:
            raise IntegrityError("INSERT", {}, Exception("duplicate key"))
        return await real_join(*args)

    session = await register_and_verify(api)
    monkeypatch.setattr(catalogue, "join_waitlist", lambda *args: racing(*args, fail_times=1))
    recovered = await api.put("/v1/me/waitlists/sv/partner", json=JOIN, headers=bearer(session))
    assert (recovered.status_code, len(attempts)) == (201, 2)

    attempts.clear()
    monkeypatch.setattr(catalogue, "join_waitlist", lambda *args: racing(*args, fail_times=2))
    failed = await api.put("/v1/me/waitlists/da/partner", json=JOIN, headers=bearer(session))
    assert (failed.status_code, failed.json()["error"]["code"], len(attempts)) == (409, "conflict", 2)


async def test_leaving_after_permission_was_withdrawn_elsewhere_still_leaves(
    db_session: AsyncSession,
) -> None:
    user = await eligible_user(db_session)
    entry, _ = await catalogue.join_waitlist(
        db_session, user, "fi", "partner", WaitlistIn.model_validate(JOIN)
    )
    consent = await db_session.get(ConsentRecord, entry.consent_id)
    assert consent is not None
    consent.revoked_at = datetime.now(UTC)
    withdrawn_at = consent.revoked_at
    await catalogue.leave_waitlist(db_session, user, "fi", "partner")
    assert consent.revoked_at == withdrawn_at, "an earlier withdrawal keeps its time"
    assert await db_session.get(WaitlistEntry, entry.id) is None
