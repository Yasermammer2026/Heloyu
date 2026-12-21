"""Operator actions on the university catalogue. Staff screens arrive in 3.8; until then the CLI
(`python -m heloyu.cli add-university`, `add-invite`) and test fixtures use these. Each action is audited."""

import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.modules.audit.service import record
from heloyu.modules.universities.models import University, UniversityDomain, UniversityInvite


def new_slug() -> str:
    return secrets.token_urlsafe(9)  # 12 URL-safe characters


async def add_university(
    session: AsyncSession,
    *,
    name: str,
    short_name: str,
    country: str,
    domains: list[str],
    city: str | None = None,
    actor_id: uuid.UUID | None = None,
) -> University:
    university = University(name=name, short_name=short_name, city=city, country=country.upper())
    session.add(university)
    await session.flush()
    for domain in domains:
        session.add(UniversityDomain(domain=domain.strip().lower(), university_id=university.id))
    record(
        session,
        "university.created",
        actor_type="staff" if actor_id else "system",
        actor_id=actor_id,
        subject_type="university",
        subject_id=university.id,
        details={"domains": len(domains)},
    )
    await session.commit()
    return university


async def add_invite(
    session: AsyncSession,
    university: University,
    *,
    slug: str | None = None,
    label: str | None = None,
    days: int | None = None,
    actor_id: uuid.UUID | None = None,
) -> UniversityInvite:
    invite = UniversityInvite(
        slug=slug or new_slug(),
        university_id=university.id,
        label=label,
        expires_at=datetime.now(UTC) + timedelta(days=days) if days else None,
        created_by=actor_id,
    )
    session.add(invite)
    await session.flush()
    record(
        session,
        "university.invite_created",
        actor_type="staff" if actor_id else "system",
        actor_id=actor_id,
        subject_type="university_invite",
        subject_id=invite.id,
        details={"university_id": str(university.id)},
    )
    await session.commit()
    return invite
