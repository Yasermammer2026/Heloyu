import uuid
from datetime import UTC, date, datetime

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import AppError, invalid, not_found
from heloyu.modules.accounts.eligibility import date_of_birth_problem
from heloyu.modules.accounts.models import ConsentKind, ConsentRecord, LegalDocument, LegalKind, User
from heloyu.modules.accounts.schemas import AccountOut


def today_utc() -> date:
    return datetime.now(UTC).date()


def check_date_of_birth(date_of_birth: date, minimum_age: int, today: date | None = None) -> None:
    problem = date_of_birth_problem(date_of_birth, today or today_utc(), minimum_age)
    if problem:
        raise invalid({"date_of_birth": [problem]})


async def current_legal(session: AsyncSession, kind: LegalKind, locale: str) -> LegalDocument:
    document = await session.scalar(
        select(LegalDocument)
        .where(LegalDocument.kind == kind, LegalDocument.locale == locale)
        .order_by(LegalDocument.published_at.desc(), LegalDocument.version.desc())
        .limit(1)
    )
    if document is None:
        raise not_found("document")
    return document


async def check_legal_versions(session: AsyncSession, terms_version: str, privacy_version: str) -> None:
    """The person must have accepted the documents currently in force (any locale has the same version)."""
    stale: dict[str, list[str]] = {}
    for kind, accepted, field in (
        (LegalKind.TERMS, terms_version, "terms_version"),
        (LegalKind.PRIVACY, privacy_version, "privacy_version"),
    ):
        current = await current_legal(session, kind, "en")
        if current.version != accepted:
            stale[field] = ["outdated_version"]
    if stale:
        raise AppError(
            409, "legal_version_outdated", "Review the latest terms and privacy notice.", fields=stale
        )


def grant(
    session: AsyncSession, user_id: uuid.UUID, kind: ConsentKind, source: str, version: str | None = None
) -> ConsentRecord:
    record = ConsentRecord(user_id=user_id, kind=kind, source=source, document_version=version)
    session.add(record)
    return record


# A consent is on while a grant of its kind is not withdrawn. Never "the newest grant": the wall clock can
# step back (seen on WSL2 hosts), so a new grant may be stamped before the one just withdrawn.
async def consent_on(session: AsyncSession, user_id: uuid.UUID, kind: ConsentKind) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    ConsentRecord.user_id == user_id,
                    ConsentRecord.kind == kind,
                    ConsentRecord.revoked_at.is_(None),
                )
            )
        )
    )


async def withdraw(session: AsyncSession, user_id: uuid.UUID, kind: ConsentKind) -> int:
    """Withdraws every grant of this kind still on; returns how many. Never stamped before its grant,
    whatever the clock does."""
    result = await session.execute(
        update(ConsentRecord)
        .where(
            ConsentRecord.user_id == user_id, ConsentRecord.kind == kind, ConsentRecord.revoked_at.is_(None)
        )
        .values(revoked_at=func.greatest(func.now(), ConsentRecord.granted_at))
        .execution_options(synchronize_session=False)
    )
    return int(result.rowcount)  # type: ignore[attr-defined]


async def find_by_subject(session: AsyncSession, subject: uuid.UUID) -> User | None:
    return await session.scalar(select(User).where(User.auth_subject == subject))


def account_out(user: User, email: str | None) -> AccountOut:
    return AccountOut.model_validate(
        {
            "id": user.id,
            "email": email,
            "status": user.status,
            "language": user.language,
            "created_at": user.created_at,
        }
    )
