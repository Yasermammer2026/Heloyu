"""Onboarding and preferences (V3 pp. 4-7; ACC-03 to ACC-06, ACC-09).

The onboarding step is derived from what has been saved, so leaving the app at any point resumes at the
first unanswered step with every saved answer.
"""

import uuid
import zoneinfo
from functools import cache

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import AppError, invalid
from heloyu.infrastructure.models import utcnow
from heloyu.modules.accounts import service as accounts
from heloyu.modules.accounts.models import AccountStatus, ConsentKind, LegalKind, User
from heloyu.modules.audit.service import record
from heloyu.modules.languages import service as catalogue
from heloyu.modules.languages.models import Language
from heloyu.modules.profiles.countries import is_country
from heloyu.modules.profiles.models import (
    Interest,
    InterestName,
    Preferences,
    Profile,
    UserInterest,
    UserLanguage,
)
from heloyu.modules.profiles.schemas import (
    AgreementIn,
    InterestOut,
    LanguagesIn,
    OnboardingOut,
    PreferencesIn,
    PreferencesOut,
    ProfileIn,
    ProfileOut,
    TargetOut,
    UserLanguagesOut,
)
from heloyu.modules.profiles.text import clean, problem

TEXT_LIMITS = {"display_name": 40, "home_region": 60, "days": 60, "reason": 140, "three_words": 60}


@cache
def _time_zones() -> frozenset[str]:
    return frozenset(zoneinfo.available_timezones())


async def profile_of(session: AsyncSession, user: User) -> Profile:
    profile = await session.get(Profile, user.id)
    if profile is None:
        profile = Profile(user_id=user.id)
        session.add(profile)
    return profile


def _unique(codes: list[str]) -> bool:
    folded = [code.strip().lower() for code in codes]
    return len(folded) == len(set(folded))


async def _resolve(session: AsyncSession, codes: list[str], field: str) -> list[Language]:
    found: list[Language] = []
    for code in codes:
        try:
            found.append(await catalogue.find(session, code))
        except AppError:
            raise invalid({field: ["unknown_language"]}) from None
    return found


async def set_languages(session: AsyncSession, user: User, data: LanguagesIn) -> None:
    target_codes = [target.code for target in data.targets]
    if not _unique(target_codes):
        raise invalid({"targets": ["duplicate"]})
    if not _unique(data.spoken):
        raise invalid({"spoken": ["duplicate"]})
    if data.active.strip().lower() not in {code.strip().lower() for code in target_codes}:
        raise invalid({"active": ["not_a_target"]})
    targets = await _resolve(session, target_codes, "targets")
    spoken = await _resolve(session, data.spoken, "spoken")
    if {language.id for language in targets} & {language.id for language in spoken}:
        raise invalid({"spoken": ["also_a_target"]})
    if any(data.spoken_levels.get(lang.code) in (None, "unknown") for lang in spoken):
        raise invalid({"spoken_levels": ["required"]})
    if data.spoken_levels.keys() - {language.code for language in spoken}:
        raise invalid({"spoken_levels": ["unknown_language"]})
    active = await catalogue.find(session, data.active)
    await session.execute(delete(UserLanguage).where(UserLanguage.user_id == user.id))
    for position, (language, target) in enumerate(zip(targets, data.targets, strict=True)):
        session.add(
            UserLanguage(
                user_id=user.id,
                language_id=language.id,
                role="target",
                level=target.level,
                is_active=language.id == active.id,
                position=position,
            )
        )
    for position, language in enumerate(spoken):
        session.add(
            UserLanguage(
                user_id=user.id,
                language_id=language.id,
                role="spoken",
                level=data.spoken_levels.get(language.code),
                position=position,
            )
        )
    await session.flush()


def _text(fields: dict[str, str | None], required: set[str]) -> dict[str, str | None]:
    tidy: dict[str, str | None] = {}
    errors: dict[str, list[str]] = {}
    for name, value in fields.items():
        text = clean(value) if value is not None else ""
        if not text:
            if name in required:
                errors[name] = ["required"]
            tidy[name] = None
            continue
        issue = problem(text) or ("too_long" if len(text) > TEXT_LIMITS[name] else None)
        if issue:
            errors[name] = [issue]
        tidy[name] = text
    if errors:
        raise invalid(errors)
    return tidy


async def set_profile(session: AsyncSession, user: User, data: ProfileIn) -> Profile:
    country = data.home_country.upper()
    if not is_country(country):
        raise invalid({"home_country": ["unknown_country"]})
    tidy = _text(data.model_dump(exclude={"home_country"}), required={"display_name"})
    profile = await profile_of(session, user)
    profile.home_country = country
    for name, value in tidy.items():
        setattr(profile, name, value)
    await session.flush()
    return profile


async def set_preferences(session: AsyncSession, user: User, data: PreferencesIn) -> Preferences:
    errors: dict[str, list[str]] = {}
    if data.timezone not in _time_zones():
        errors["timezone"] = ["unknown_time_zone"]
    if data.scope == "country" and not (await profile_of(session, user)).home_country:
        errors["home_country"] = ["required_for_country_scope"]
    codes = list(dict.fromkeys(code.strip().lower() for code in data.interests))
    interests = list(await session.scalars(select(Interest).where(Interest.code.in_(codes), Interest.listed)))
    if len(interests) != len(codes):
        errors["interests"] = ["unknown_interest"]
    if errors:
        raise invalid(errors)
    if data.scope in ("campus", "students") and not await catalogue.campus_scope_allowed(session, user):
        raise AppError(
            409, "campus_needs_membership", "Verify your university email to use either university scope."
        )

    profile = await profile_of(session, user)
    profile.gender = data.gender
    await session.execute(delete(UserInterest).where(UserInterest.user_id == user.id))
    for interest in interests:
        session.add(UserInterest(user_id=user.id, interest_id=interest.id))
    preferences = await session.get(Preferences, user.id)
    if preferences is None:
        preferences = Preferences(user_id=user.id)
        session.add(preferences)
    preferences.modes = list(dict.fromkeys(data.modes))
    preferences.formats = list(dict.fromkeys(data.formats))
    preferences.usually_free = list(dict.fromkeys(data.usually_free))
    preferences.comfortable_with = data.comfortable_with
    preferences.scope = data.scope
    preferences.timezone = data.timezone
    if "frequency" in data.model_fields_set:  # omitted (as onboarding does): keep the saved answer
        preferences.frequency = data.frequency
    await session.flush()
    return preferences


async def languages_out(session: AsyncSession, user_id: uuid.UUID, locale: str) -> UserLanguagesOut:
    rows = list(
        await session.scalars(
            select(UserLanguage)
            .where(UserLanguage.user_id == user_id)
            .order_by(UserLanguage.role, UserLanguage.position)
        )
    )
    languages = {
        language.id: language
        for language in await session.scalars(
            select(Language).where(Language.id.in_([row.language_id for row in rows]))
        )
    }
    named = await catalogue.language_outs(session, [languages[row.language_id] for row in rows], locale)
    targets = [
        TargetOut(language=out, level=row.level or "unknown", active=row.is_active)
        for row, out in zip(rows, named, strict=True)
        if row.role == "target"
    ]
    spoken = [out for row, out in zip(rows, named, strict=True) if row.role == "spoken"]
    return UserLanguagesOut.model_validate(
        {
            "targets": targets,
            "spoken": spoken,
            "spoken_levels": {
                languages[row.language_id].code: row.level
                for row in rows
                if row.role == "spoken" and row.level
            },
        }
    )


async def _interest_codes(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    return list(
        await session.scalars(
            select(Interest.code)
            .join(UserInterest, UserInterest.interest_id == Interest.id)
            .where(UserInterest.user_id == user_id)
            .order_by(Interest.sort_order, Interest.code)
        )
    )


async def spark_enabled(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return await accounts.consent_on(session, user_id, ConsentKind.AI_ASSIST)


async def onboarding(session: AsyncSession, user: User, locale: str) -> OnboardingOut:
    languages = await languages_out(session, user.id, locale)
    profile = await session.get(Profile, user.id)
    preferences = await session.get(Preferences, user.id)
    if (
        not any(target.active for target in languages.targets)
        or not languages.spoken
        or any(languages.spoken_levels.get(lang.code) in (None, "unknown") for lang in languages.spoken)
    ):
        step = "languages"
    elif profile is None or not profile.display_name or not profile.home_country:
        step = "you"
    elif preferences is None or not profile.gender or not await _interest_codes(session, user.id):
        step = "rhythm"
    elif await _agreed(session, user):
        step = "questions"
    else:
        step = "promise"
    profile_out = ProfileOut.model_validate(
        {name: getattr(profile, name, None) for name in ProfileOut.model_fields}
    )
    preferences_out = None
    if preferences is not None:
        preferences_out = PreferencesOut.model_validate(
            {
                "interests": await _interest_codes(session, user.id),
                "modes": preferences.modes,
                "formats": preferences.formats,
                "usually_free": preferences.usually_free,
                "comfortable_with": preferences.comfortable_with,
                "scope": preferences.scope,
                "timezone": preferences.timezone,
                "frequency": preferences.frequency,
            }
        )
    return OnboardingOut.model_validate(
        {
            "step": step,
            "languages": languages,
            "profile": profile_out,
            "preferences": preferences_out,
            "spark": await spark_enabled(session, user.id),
        }
    )


async def _current_rules_accepted(session: AsyncSession, user: User) -> bool:
    from heloyu.modules.accounts.models import ConsentRecord

    rules = await accounts.current_legal(session, LegalKind.COMMUNITY_RULES, "en")
    return (
        await session.scalar(
            select(ConsentRecord.id).where(
                ConsentRecord.user_id == user.id,
                ConsentRecord.kind == ConsentKind.COMMUNITY_RULES,
                ConsentRecord.document_version == rules.version,
                ConsentRecord.revoked_at.is_(None),
            )
        )
        is not None
    )


async def _agreed(session: AsyncSession, user: User) -> bool:
    from heloyu.modules.questions.service import accepted

    return await _current_rules_accepted(session, user) and await accepted(session, user.id)


async def _pending(session: AsyncSession, user: User) -> OnboardingOut:
    await session.refresh(user, with_for_update=True)
    if user.status != AccountStatus.ONBOARDING:
        raise AppError(409, "already_onboarded", "Onboarding is already complete.")
    return await onboarding(session, user, user.language)


async def agree(session: AsyncSession, user: User, data: AgreementIn) -> None:
    """Save the two required records together. Retrying never creates a second grant."""
    state = await _pending(session, user)
    if state.step not in ("promise", "questions"):
        raise AppError(
            409, "onboarding_incomplete", "Some answers are still missing.", fields={state.step: ["missing"]}
        )
    rules = await accounts.current_legal(session, LegalKind.COMMUNITY_RULES, "en")
    if rules.version != data.community_rules_version:
        raise AppError(
            409,
            "legal_version_outdated",
            "Review the latest community rules.",
            fields={"community_rules_version": ["outdated_version"]},
        )
    if state.step == "questions":
        return
    if not await _current_rules_accepted(session, user):
        accounts.grant(session, user.id, ConsentKind.COMMUNITY_RULES, "onboarding", rules.version)
    from heloyu.modules.questions.service import accepted

    if not await accepted(session, user.id):
        accounts.grant(session, user.id, ConsentKind.AI_PROFILE, "onboarding", data.notice_version)
    await session.flush()


async def complete(session: AsyncSession, user: User) -> None:
    """Only final answers count. An interrupted client can retry after answering."""
    from heloyu.modules.questions.service import finished

    state = await _pending(session, user)
    if state.step != "questions" or not await finished(session, user.id):
        raise AppError(
            409, "onboarding_incomplete", "Finish onboarding first.", fields={state.step: ["missing"]}
        )
    user.status = AccountStatus.ACTIVE
    user.onboarded_at = utcnow()
    record(
        session,
        "account.onboarded",
        actor_type="user",
        actor_id=user.id,
        subject_type="user",
        subject_id=user.id,
        details={"spark": False},
    )
    await session.flush()


async def interests(session: AsyncSession, locale: str) -> list[InterestOut]:
    rows = await session.execute(
        select(Interest.code, InterestName.locale, InterestName.name)
        .join(InterestName, InterestName.interest_id == Interest.id)
        .where(Interest.listed, InterestName.locale.in_({locale, "en"}))
        .order_by(Interest.sort_order, Interest.code)
    )
    names: dict[str, dict[str, str]] = {}
    for code, name_locale, name in rows.all():
        names.setdefault(code, {})[name_locale] = name
    return [InterestOut(code=code, name=by.get(locale) or by["en"]) for code, by in names.items()]
