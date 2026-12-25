"""The owner's profile and settings after onboarding (V3 p. 27; ACC-10, ACC-11, ACC-12, SAF-06).

Visibility is enforced here, on the server: `preview` returns exactly what the policy lets a viewer read,
and no other-person endpoint exists until relationships arrive in Phase 4.
"""

import uuid
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import AppError, invalid
from heloyu.modules.accounts import service as accounts
from heloyu.modules.accounts.models import ConsentKind, User
from heloyu.modules.audit.service import record
from heloyu.modules.languages.models import Scope
from heloyu.modules.media import service as media
from heloyu.modules.profiles import service as profiles
from heloyu.modules.profiles.countries import is_country
from heloyu.modules.profiles.models import FieldVisibility, Preferences, Profile, UserSettings
from heloyu.modules.profiles.schemas import (
    MyProfileOut,
    Notifications,
    PersonLineOut,
    PersonOut,
    PreviewOut,
    ProfileLineOut,
    QuietHours,
    SettingsIn,
    SettingsOut,
)
from heloyu.modules.profiles.visibility import (
    FIELDS,
    PHOTO,
    SETTABLE,
    Relationship,
    Tier,
    age_on,
    photo_visible,
    tier_of,
    visible_lines,
)
from heloyu.modules.universities import service as campus

NOTIFICATIONS = {
    "partner_messages": "notify_partner_messages",
    "circle_replies": "notify_circle_replies",
    "gathering_reminders": "notify_gathering_reminders",
    "reading_nudges": "notify_reading_nudges",
    "new_introductions": "notify_new_introductions",
}


async def tiers(session: AsyncSession, user_id: uuid.UUID) -> dict[str, str]:
    rows = await session.scalars(select(FieldVisibility).where(FieldVisibility.user_id == user_id))
    return {row.field: row.tier for row in rows}


async def _tiers(session: AsyncSession, user: User) -> dict[str, str]:
    return await tiers(session, user.id)


async def _values(session: AsyncSession, user: User) -> dict[str, str | None]:
    profile = await session.get(Profile, user.id)
    from heloyu.modules.questions.models import ProfileAnswer

    reason = await session.get(ProfileAnswer, (user.id, "motivation"))
    state = await campus.campus(session, user)
    membership = state.membership
    university = membership.university.short_name if membership and membership.status == "active" else None
    age = str(age_on(user.date_of_birth, date.today())) if user.date_of_birth else None
    return {
        "home_region": profile.home_region if profile else None,
        "days": profile.days if profile else None,
        "home_country": profile.home_country if profile else None,
        "reason": reason.body if reason and reason.state == "answered" else None,
        "three_words": profile.three_words if profile else None,
        "age": age,
        "university": university,
    }


async def my_profile(session: AsyncSession, user: User, locale: str) -> MyProfileOut:
    profile = await session.get(Profile, user.id)
    values = await _values(session, user)
    tiers = await _tiers(session, user)
    languages = await profiles.languages_out(session, user.id, locale)
    active = next((target.language for target in languages.targets if target.active), None)
    return MyProfileOut(
        display_name=profile.display_name if profile else None,
        active_language=active,
        photo=media.photo_out(await media.current_photo(session, user.id)),
        photo_visibility=tier_of(tiers, PHOTO).value,
        lines=[
            ProfileLineOut(field=field, value=values[field], visibility=tier_of(tiers, field).value)
            for field in FIELDS
        ],
    )


async def set_visibility(session: AsyncSession, user: User, field: str, tier: str) -> None:
    if field not in SETTABLE:
        raise AppError(404, "unknown_field", "There is no such profile line.")
    row = await session.get(FieldVisibility, (user.id, field))
    if row is None:
        session.add(FieldVisibility(user_id=user.id, field=field, tier=Tier(tier).value))
    else:
        row.tier = Tier(tier).value
    await session.flush()


async def preview(session: AsyncSession, user: User, viewer: Relationship) -> PreviewOut:
    """Exactly what the policy shows a match or someone close: the owner's "see it as" view."""
    profile = await session.get(Profile, user.id)
    tiers = await _tiers(session, user)
    shown = visible_lines(await _values(session, user), tiers, viewer)
    return PreviewOut(
        viewer=viewer,
        display_name=profile.display_name if profile else None,
        photo_shown=photo_visible(tiers, viewer) and await media.current_photo(session, user.id) is not None,
        lines=[
            ProfileLineOut(field=field, value=value, visibility=tier_of(tiers, field).value)
            for field, value in shown.items()
        ],
    )


# --- settings -------------------------------------------------------------------------------------
def _hhmm(value: time) -> str:
    return value.strftime("%H:%M")


def _time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


async def _settings_row(session: AsyncSession, user: User) -> UserSettings:
    row = await session.get(UserSettings, user.id)
    if row is None:
        row = UserSettings(user_id=user.id)
        session.add(row)
        await session.flush()
    return row


async def settings(session: AsyncSession, user: User) -> SettingsOut:
    row = await _settings_row(session, user)
    preferences = await session.get(Preferences, user.id)
    profile = await session.get(Profile, user.id)
    return SettingsOut(
        matching_paused=row.matching_paused,
        spark=await profiles.spark_enabled(session, user.id),
        quiet_hours=QuietHours(
            enabled=row.quiet_hours, start=_hhmm(row.quiet_start), end=_hhmm(row.quiet_end)
        ),
        larger_text=row.larger_text,
        share_local_time=row.share_local_time,
        notifications=Notifications(**{name: getattr(row, column) for name, column in NOTIFICATIONS.items()}),
        frequency=preferences.frequency if preferences else None,
        scope=preferences.scope if preferences else None,
        home_country=profile.home_country if profile else None,
    )


async def _set_spark(session: AsyncSession, user: User, enabled: bool) -> None:
    """Spark is a separate, revocable consent (ACC-09); never a condition of using Heloyu."""
    if await accounts.consent_on(session, user.id, ConsentKind.AI_ASSIST):  # on now
        if enabled:
            return
        await accounts.withdraw(session, user.id, ConsentKind.AI_ASSIST)
    else:
        if not enabled:
            return
        accounts.grant(session, user.id, ConsentKind.AI_ASSIST, "settings")
    record(
        session,
        "consent.ai_assist_" + ("granted" if enabled else "revoked"),
        actor_type="user",
        actor_id=user.id,
        subject_type="user",
        subject_id=user.id,
    )


async def update_settings(session: AsyncSession, user: User, data: SettingsIn) -> SettingsOut:
    row = await _settings_row(session, user)
    sent = data.model_fields_set
    if "matching_paused" in sent and data.matching_paused is not None:
        row.matching_paused = data.matching_paused
    if "larger_text" in sent and data.larger_text is not None:
        row.larger_text = data.larger_text
    if "share_local_time" in sent and data.share_local_time is not None:
        row.share_local_time = data.share_local_time
    if data.quiet_hours is not None:
        start, end = _time(data.quiet_hours.start), _time(data.quiet_hours.end)
        if start == end:
            raise invalid({"quiet_hours": ["empty_range"]})
        row.quiet_hours, row.quiet_start, row.quiet_end = data.quiet_hours.enabled, start, end
    if data.notifications is not None:
        for name, column in NOTIFICATIONS.items():
            setattr(row, column, getattr(data.notifications, name))
    if data.spark is not None:
        await _set_spark(session, user, data.spark)
    if data.frequency is not None or data.scope is not None or data.home_country is not None:
        await _set_rhythm(session, user, data)
    await session.flush()
    return await settings(session, user)


async def _set_rhythm(session: AsyncSession, user: User, data: SettingsIn) -> None:
    preferences = await session.get(Preferences, user.id)
    if preferences is None:
        raise AppError(409, "onboarding_incomplete", "Finish onboarding first.")
    profile = await profiles.profile_of(session, user)
    if data.home_country is not None:
        country = data.home_country.upper()
        if not is_country(country):
            raise invalid({"home_country": ["unknown_country"]})
        profile.home_country = country
    if data.frequency is not None:
        preferences.frequency = data.frequency
    if data.scope is not None:
        if data.scope in (Scope.CAMPUS.value, Scope.STUDENTS.value) and not await campus.campus_scope_allowed(
            session, user
        ):
            raise AppError(
                409, "campus_needs_membership", "Both university scopes require a verified university email."
            )
        if data.scope == Scope.COUNTRY.value and not profile.home_country:
            raise invalid({"home_country": ["required_for_country_scope"]})
        preferences.scope = data.scope


async def seen_by(
    session: AsyncSession,
    owner: User,
    relationship: Relationship,
    *,
    blocked: bool,
    locale: str | None = None,
) -> PersonOut:
    """Another person, exactly as `relationship` may see them: the lines and photo their tiers allow."""
    profile = await session.get(Profile, owner.id)
    tiers = await _tiers(session, owner)
    shown = visible_lines(await _values(session, owner), tiers, relationship, blocked=blocked)
    # Hidden lines belong in the owner's editor only, including for their own room card.
    if relationship == "self":
        shown = {key: value for key, value in shown.items() if tier_of(tiers, key).value != "hidden"}
    photo = photo_visible(tiers, relationship, blocked=blocked) and (
        await media.current_photo(session, owner.id) is not None
    )
    from heloyu.modules.profiles.page import public_page

    return PersonOut(
        approved_page=await public_page(session, owner, locale, relationship, blocked) if locale else {},
        user_id=owner.id,
        display_name=profile.display_name if profile else None,
        hello=profile.hello if profile else None,
        photo_shown=photo,
        lines=[PersonLineOut(field=field, value=value) for field, value in shown.items()],
        test=owner.is_fictional,
    )
