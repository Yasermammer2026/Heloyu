"""Your hello (brief §5.3 screen 4, §2.10): one optional line of up to 140 characters, the first thing
people you're introduced to read. One per person. Links and contact details are refused with a kind
reason, because contact happens inside Heloyu, after both people say yes."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import invalid
from heloyu.modules.enrichment.scrub import scrub
from heloyu.modules.profiles.models import Profile
from heloyu.modules.profiles.text import clean, problem

LIMIT = 140


def check(text: str | None) -> str | None:
    """The hello as it will be stored, or a 422 naming what to change. Empty means no hello."""
    if text is None:
        return None
    tidy = clean(text)
    if not tidy:
        return None
    if reason := problem(tidy):
        raise invalid({"text": [reason]})
    if len(tidy) > LIMIT:
        raise invalid({"text": ["too_long"]})
    if scrub(tidy) != tidy:
        raise invalid({"text": ["contact_details"]}, "Keep contact details out of your hello.")
    return tidy


async def read(session: AsyncSession, user_id: uuid.UUID) -> str | None:
    profile = await session.get(Profile, user_id)
    return profile.hello if profile else None


async def save(session: AsyncSession, user_id: uuid.UUID, text: str | None) -> str | None:
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise invalid({"text": ["onboarding_unfinished"]}, "Finish setting up first.")
    profile.hello = check(text)
    await session.flush()
    return profile.hello
