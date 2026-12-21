"""Safety rules other modules rely on: blocks (two-way), report severity and the case state machine."""

import uuid

from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.modules.safety.models import Block, CaseStatus, ReportCategory, Severity

SEVERITY: dict[ReportCategory, Severity] = {
    ReportCategory.THREATS: Severity.URGENT,
    ReportCategory.UNDERAGE: Severity.URGENT,
    ReportCategory.UNWANTED_SEXUAL: Severity.HIGH,
    ReportCategory.HATE: Severity.HIGH,
    ReportCategory.SCAM: Severity.HIGH,
    ReportCategory.IMPERSONATION: Severity.HIGH,
    ReportCategory.HARASSMENT: Severity.MEDIUM,
    ReportCategory.ABUSIVE_CONTENT: Severity.MEDIUM,
    ReportCategory.SPAM: Severity.LOW,
    ReportCategory.MISUSE_OF_LEARNING: Severity.LOW,
    ReportCategory.OTHER: Severity.LOW,
}
_RANK = {Severity.LOW: 0, Severity.MEDIUM: 1, Severity.HIGH: 2, Severity.URGENT: 3}

# Human review only: nothing moves a case on its own except a new report joining it.
TRANSITIONS: dict[CaseStatus, frozenset[CaseStatus]] = {
    CaseStatus.OPEN: frozenset({CaseStatus.IN_REVIEW, CaseStatus.DISMISSED}),
    CaseStatus.IN_REVIEW: frozenset({CaseStatus.ACTIONED, CaseStatus.DISMISSED}),
    CaseStatus.ACTIONED: frozenset({CaseStatus.CLOSED}),
    CaseStatus.DISMISSED: frozenset({CaseStatus.CLOSED}),
    CaseStatus.CLOSED: frozenset({CaseStatus.IN_REVIEW}),  # reopened with new information
}


def severity_of(category: ReportCategory) -> Severity:
    return SEVERITY[category]


def higher(a: Severity, b: Severity) -> Severity:
    return a if _RANK[a] >= _RANK[b] else b


def can_move(current: CaseStatus, target: CaseStatus) -> bool:
    return target in TRANSITIONS[current]


def _between(a: uuid.UUID, b: uuid.UUID):  # type: ignore[no-untyped-def]
    return or_(
        (Block.blocker_id == a) & (Block.blocked_id == b),
        (Block.blocker_id == b) & (Block.blocked_id == a),
    )


async def is_blocked(session: AsyncSession, a: uuid.UUID, b: uuid.UUID) -> bool:
    """True if either person blocked the other. Every later feature (matching, rooms, messages,
    notifications, profile reads) must check this before letting one reach the other."""
    return bool(await session.scalar(select(exists().where(_between(a, b)))))


async def blocked_either_way(session: AsyncSession, user_id: uuid.UUID) -> set[uuid.UUID]:
    """Everyone this person blocked or was blocked by, for filtering lists."""
    rows = await session.execute(
        select(Block.blocker_id, Block.blocked_id).where(
            or_(Block.blocker_id == user_id, Block.blocked_id == user_id)
        )
    )
    return {blocked if blocker == user_id else blocker for blocker, blocked in rows.all()}
