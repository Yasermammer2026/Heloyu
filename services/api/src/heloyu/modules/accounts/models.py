import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, updated_at, uuid_pk


class AccountStatus(enum.StrEnum):
    PENDING_ELIGIBILITY = "pending_eligibility"  # external sign-in, no date of birth yet
    ONBOARDING = "onboarding"  # eligible; finishing V3 pp. 4-7 (attestation on p. 7 activates)
    ACTIVE = "active"
    RESTRICTED = "restricted"  # moderation restriction; no access
    DELETION_PENDING = "deletion_pending"  # cancellable grace period
    DELETED = "deleted"


class ConsentKind(enum.StrEnum):
    TERMS = "terms"
    PRIVACY = "privacy"
    COMMUNITY_RULES = "community_rules"
    ADULT_ATTESTATION = "adult_attestation"
    WAITLIST_CONTACT = "waitlist_contact"
    AI_ASSIST = "ai_assist"  # optional (Spark); never a condition of using Heloyu
    AI_PROFILE = "ai_profile"  # optional AI help with the matching profile (Phase 4.2); separate from Spark


class LegalKind(enum.StrEnum):
    TERMS = "terms"
    PRIVACY = "privacy"
    COMMUNITY_RULES = "community_rules"


def _values(kind: type[enum.StrEnum]) -> str:
    return ", ".join(f"'{member.value}'" for member in kind)


class User(Base):
    """A Heloyu account. Credentials live in GoTrue (`auth_subject`); Heloyu holds no password."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(f"status IN ({_values(AccountStatus)})", name="status_known"),
        CheckConstraint(
            "status IN ('pending_eligibility', 'deleted') OR date_of_birth IS NOT NULL",
            name="eligible_has_date_of_birth",
        ),
        CheckConstraint("language IN ('en', 'ar')", name="language_supported"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    auth_subject: Mapped[uuid.UUID] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(String(32), default=AccountStatus.ONBOARDING)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    language: Mapped[str] = mapped_column(String(8), default="en")
    adult_attested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Development/test-only fictional people (safety demo); never matched, never able to sign in.
    is_fictional: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class LegalDocument(Base):
    """A versioned legal text per locale. Phase 3 texts are drafts pending legal review."""

    __tablename__ = "legal_documents"
    __table_args__ = (
        UniqueConstraint("kind", "version", "locale", name="uq_legal_documents_kind_version_locale"),
        CheckConstraint(f"kind IN ({_values(LegalKind)})", name="kind_known"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(32))
    version: Mapped[str] = mapped_column(String(32))
    locale: Mapped[str] = mapped_column(String(8))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    is_draft: Mapped[bool] = mapped_column(default=True)
    published_at: Mapped[datetime] = created_at()


class ConsentRecord(Base):
    """One grant (and optional later revocation) of a consent or attestation."""

    __tablename__ = "consent_records"
    __table_args__ = (
        CheckConstraint(f"kind IN ({_values(ConsentKind)})", name="kind_known"),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= granted_at", name="revoked_after_granted"),
        Index("ix_consent_records_user_kind", "user_id", "kind"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))
    document_version: Mapped[str | None] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(32))  # registration | onboarding | settings | waitlist
    granted_at: Mapped[datetime] = created_at()
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
