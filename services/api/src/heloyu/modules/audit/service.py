import hashlib
import uuid
from typing import Any, Literal

from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import request_id_var
from heloyu.modules.audit.models import AuditEvent

ActorType = Literal["user", "staff", "system"]


def hash_ip(ip: str | None) -> str | None:
    """Pseudonymous IP for abuse correlation; the raw address is never stored."""
    return hashlib.sha256(f"heloyu-ip:{ip}".encode()).hexdigest() if ip else None


def record(
    session: AsyncSession,
    action: str,
    *,
    actor_type: ActorType,
    actor_id: uuid.UUID | None = None,
    subject_type: str | None = None,
    subject_id: uuid.UUID | None = None,
    ip: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    """Adds an audit event to the session; it commits with the caller's transaction."""
    event = AuditEvent(
        action=action,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type=subject_type,
        subject_id=subject_id,
        request_id=request_id_var.get(),
        ip_hash=hash_ip(ip),
        details=details or {},
    )
    session.add(event)
    return event
