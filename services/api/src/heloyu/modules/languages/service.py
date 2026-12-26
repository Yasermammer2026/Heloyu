"""Language catalogue search and waiting lists (LAN-01, LAN-03)."""

import uuid
from collections.abc import Sequence

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import AppError, invalid, not_found
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts import service as accounts
from heloyu.modules.accounts.models import ConsentKind, ConsentRecord, User
from heloyu.modules.languages.models import (
    Language,
    LanguageName,
    MatchingStatus,
    Scope,
    WaitlistEntry,
    WaitlistFormat,
)
from heloyu.modules.languages.schemas import LanguageDetail, LanguageOut, WaitlistIn, WaitlistOut
from heloyu.modules.languages.search import contains_pattern, search_key
from heloyu.modules.universities import service as campus

FALLBACK_LOCALE = "en"


async def language_outs(
    session: AsyncSession, languages: Sequence[Language], locale: str
) -> list[LanguageOut]:
    """Catalogue rows as API objects, named in `locale` (English when a language has no name there)."""
    ids = [language.id for language in languages]
    if not ids:
        return []
    names: dict[tuple[uuid.UUID, str], str] = {
        (row.language_id, row.locale): row.name
        for row in await session.scalars(
            select(LanguageName).where(
                LanguageName.language_id.in_(ids),
                LanguageName.is_primary,
                LanguageName.locale.in_({locale, FALLBACK_LOCALE}),
            )
        )
    }
    parent_ids = {language.parent_id for language in languages if language.parent_id}
    parents: dict[uuid.UUID, str] = {}
    if parent_ids:
        rows = await session.execute(select(Language.id, Language.code).where(Language.id.in_(parent_ids)))
        parents = dict(rows.all())  # a list of pairs; dict(Result) would misread it as a mapping
    return [
        LanguageOut(
            code=language.code,
            name=names.get((language.id, locale))
            or names.get((language.id, FALLBACK_LOCALE))
            or language.native_name,
            native_name=language.native_name,
            script=language.script,
            direction="rtl" if language.direction == "rtl" else "ltr",
            parent_code=parents.get(language.parent_id) if language.parent_id else None,
            matching_status=MatchingStatus(language.matching_status).value,
            ui_localized=language.ui_localized,
            ai_supported=language.ai_supported,
            level_scale=language.level_scale,
        )
        for language in languages
    ]


async def search(
    session: AsyncSession, query: str, locale: str, limit: int, offset: int
) -> tuple[list[LanguageOut], int | None]:
    """Listed languages whose name in any locale or script contains the query, best matches first.

    Ranking: a whole name, then the start of a name, then the start of a word, then anywhere; ties keep
    the catalogue's own order. An empty query lists the catalogue in its order.
    """
    key = search_key(query)
    statement = select(Language).where(Language.listed)
    if key:
        escaped = contains_pattern(key)[1:-1]
        rank = func.min(
            case(
                (LanguageName.search_key == key, 0),
                (LanguageName.search_key.like(f"{escaped}%", escape="\\"), 1),
                (LanguageName.search_key.like(f"% {escaped}%", escape="\\"), 2),
                else_=3,
            )
        )
        statement = (
            statement.join(LanguageName, LanguageName.language_id == Language.id)
            .where(LanguageName.search_key.like(contains_pattern(key), escape="\\"))
            .group_by(Language.id)
            .order_by(rank)
        )
    statement = statement.order_by(Language.sort_order, Language.code).offset(offset).limit(limit + 1)
    found = list(await session.scalars(statement))
    next_offset = offset + limit if len(found) > limit else None
    return await language_outs(session, found[:limit], locale), next_offset


async def find(session: AsyncSession, code: str) -> Language:
    """A listed language by its code, in any letter case."""
    language = await session.scalar(
        select(Language).where(func.lower(Language.code) == code.strip().lower(), Language.listed)
    )
    if language is None:
        raise not_found("language")
    return language


async def detail(session: AsyncSession, code: str, locale: str) -> LanguageDetail:
    language = await find(session, code)
    dialects = list(
        await session.scalars(
            select(Language)
            .where(Language.parent_id == language.id, Language.listed)
            .order_by(Language.sort_order, Language.code)
        )
    )
    (own,) = await language_outs(session, [language], locale)
    return LanguageDetail(**own.model_dump(), dialects=await language_outs(session, dialects, locale))


async def campus_scope_allowed(session: AsyncSession, user: User) -> bool:
    """Campus needs a current, verified university membership (ACC-06, Campus Connect)."""
    return await campus.campus_scope_allowed(session, user)


async def join_waitlist(
    session: AsyncSession, user: User, code: str, format_: str, data: WaitlistIn
) -> tuple[WaitlistEntry, bool]:
    """Add the person to a language's waiting list, or update their entry. Returns (entry, created)."""
    language = await find(session, code)
    if language.matching_status == MatchingStatus.OPEN:
        raise AppError(409, "language_open", "This language is open: you can be matched now.")
    if language.matching_status == MatchingStatus.CLOSED:
        raise AppError(409, "waitlist_closed", "This language has no waiting list yet.")
    if data.scope in (Scope.CAMPUS.value, Scope.STUDENTS.value) and not await campus_scope_allowed(
        session, user
    ):
        raise AppError(
            409, "campus_needs_membership", "Verify your university email to use either university scope."
        )
    offered_id: uuid.UUID | None = None
    if data.offered_language:
        try:
            offered = await find(session, data.offered_language)
        except AppError:
            raise invalid({"offered_language": ["unknown_language"]}) from None
        if offered.id == language.id:
            raise invalid({"offered_language": ["same_as_language"]})
        offered_id = offered.id
    entry = await session.scalar(
        select(WaitlistEntry).where(
            WaitlistEntry.user_id == user.id,
            WaitlistEntry.language_id == language.id,
            WaitlistEntry.format == format_,
        )
    )
    created = entry is None
    if entry is None:
        consent = accounts.grant(session, user.id, ConsentKind.WAITLIST_CONTACT, "waitlist")
        await session.flush()
        entry = WaitlistEntry(user_id=user.id, language_id=language.id, format=format_, consent_id=consent.id)
        session.add(entry)
    entry.level = data.level
    entry.scope = data.scope
    entry.offered_language_id = offered_id
    await session.flush()
    return entry, created


async def leave_waitlist(session: AsyncSession, user: User, code: str, format_: str) -> None:
    """Remove the entry and withdraw its contact permission. Leaving a list one is not on is not an error."""
    language = await find(session, code)
    entry = await session.scalar(
        select(WaitlistEntry).where(
            WaitlistEntry.user_id == user.id,
            WaitlistEntry.language_id == language.id,
            WaitlistEntry.format == format_,
        )
    )
    if entry is None:
        return
    consent = await session.get(ConsentRecord, entry.consent_id)
    if consent is not None and consent.revoked_at is None:
        consent.revoked_at = max(
            utcnow(), consent.granted_at
        )  # never before the grant (the clock can step back)
    await session.delete(entry)
    await session.flush()


async def waitlists(session: AsyncSession, user: User, locale: str) -> list[WaitlistOut]:
    # A stable order that never depends on the clock: catalogue order, then Partner before Circle.
    entries = list(
        await session.scalars(
            select(WaitlistEntry)
            .join(Language, Language.id == WaitlistEntry.language_id)
            .where(WaitlistEntry.user_id == user.id)
            .order_by(
                Language.sort_order,
                Language.code,
                case((WaitlistEntry.format == WaitlistFormat.PARTNER, 0), else_=1),
            )
        )
    )
    return [await waitlist_out(session, entry, locale) for entry in entries]


async def waitlist_out(session: AsyncSession, entry: WaitlistEntry, locale: str) -> WaitlistOut:
    ids = [entry.language_id] + ([entry.offered_language_id] if entry.offered_language_id else [])
    languages = {
        language.id: language
        for language in await session.scalars(select(Language).where(Language.id.in_(ids)))
    }
    language_out, *offered_out = await language_outs(session, [languages[i] for i in ids], locale)
    return WaitlistOut.model_validate(
        {
            "language": language_out,
            "offered_language": offered_out[0] if offered_out else None,
            "format": entry.format,
            "level": entry.level,
            "scope": entry.scope,
            "joined_at": entry.created_at,
        }
    )
