import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from heloyu.infrastructure.db import Base
from heloyu.infrastructure.models import created_at, updated_at, uuid_pk


class UniversityStatus(enum.StrEnum):
    ACTIVE = "active"  # people can verify and use Campus
    PAUSED = "paused"  # kept, but verification and Campus are off


class University(Base):
    """A university or college that offers Campus Connect. Operational data (staff manage it, 3.8): no
    universities are seeded in production. `country` is the institution's verified country, separate
    from any person's self-declared home country."""

    __tablename__ = "universities"
    __table_args__ = (
        CheckConstraint("country ~ '^[A-Z]{2}$'", name="country_is_iso3166"),
        CheckConstraint("status IN ('active', 'paused')", name="status_known"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(120))
    short_name: Mapped[str] = mapped_column(String(40))  # "Kestrel" in "Your Kestrel email"
    city: Mapped[str | None] = mapped_column(String(80))
    country: Mapped[str] = mapped_column(String(2))
    status: Mapped[str] = mapped_column(String(16), default=UniversityStatus.ACTIVE)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class UniversityDomain(Base):
    """An e-mail domain the university issues. Subdomains match too (mail.kestrel.example)."""

    __tablename__ = "university_domains"
    __table_args__ = (
        CheckConstraint("domain = lower(domain)", name="domain_lowercase"),
        CheckConstraint(
            r"domain ~ '^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]$'", name="domain_valid"
        ),
    )

    domain: Mapped[str] = mapped_column(String(253), primary_key=True)
    university_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = created_at()


class UniversityInvite(Base):
    """A shareable invite link (heloyu://invite/<slug>). It attributes sign-ups to a university or a
    programme without revealing who joined (LAN-05). It never bypasses eligibility or consent."""

    __tablename__ = "university_invites"
    __table_args__ = (CheckConstraint("slug ~ '^[A-Za-z0-9_-]{6,40}$'", name="slug_valid"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    university_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str | None] = mapped_column(String(80))  # internal, e.g. "Freshers' week 2027"
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None]  # staff member (3.8); None when made with the CLI
    created_at: Mapped[datetime] = created_at()


class InviteAttribution(Base):
    """Which invite brought a person, once (first invite wins). Staff see counts per invite, never the
    people."""

    __tablename__ = "invite_attributions"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    invite_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("university_invites.id", ondelete="CASCADE"), index=True
    )
    attributed_at: Mapped[datetime] = created_at()


class UniversityMembership(Base):
    """A verified university affiliation (ACC-07): proof that the person could read mail at a
    university address, nothing more. Not identity verification and not a safety signal (SAF-05).
    The institutional address itself is never stored: `email_hash` is a keyed HMAC used only so one
    address backs one account."""

    __tablename__ = "university_memberships"
    __table_args__ = (
        Index(
            "uq_university_memberships_active_user",
            "user_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
        Index(
            "uq_university_memberships_active_email",
            "email_hash",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
        CheckConstraint("expires_at > verified_at", name="expires_after_verified"),
        CheckConstraint(
            "revoked_reason IS NULL OR revoked_reason IN ('left', 'replaced', 'staff')",
            name="revoked_reason_known",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    university_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"), index=True
    )
    email_hash: Mapped[str] = mapped_column(String(64))
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_reason: Mapped[str | None] = mapped_column(String(16))
