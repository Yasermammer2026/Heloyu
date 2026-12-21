"""Who may call `/admin/v1`: an active staff member whose session passed TOTP (aal2), with the permission the
route names. Product accounts are never staff, and staff tokens are refused by product routes (no account)."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import TokenClaims, authenticated_claims
from heloyu.core.errors import forbidden, unauthorized
from heloyu.infrastructure.db import get_session
from heloyu.modules.staff.models import StaffMember
from heloyu.modules.staff.permissions import Permission, allowed


@dataclass
class StaffPrincipal:
    member: StaffMember
    claims: TokenClaims
    access_token: str


async def _member(
    authenticated: Annotated[tuple[TokenClaims, str], Depends(authenticated_claims)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> StaffPrincipal:
    claims, token = authenticated
    member = await session.scalar(select(StaffMember).where(StaffMember.auth_subject == claims.subject))
    if member is None or not member.active:
        raise forbidden("not_staff", "This account has no staff access.")
    return StaffPrincipal(member=member, claims=claims, access_token=token)


async def first_factor_staff(principal: Annotated[StaffPrincipal, Depends(_member)]) -> StaffPrincipal:
    """Password checked, TOTP not yet: only the MFA routes accept this."""
    return principal


async def staff(principal: Annotated[StaffPrincipal, Depends(_member)]) -> StaffPrincipal:
    if principal.claims.aal != "aal2":
        raise unauthorized("mfa_required", "Confirm with your authenticator app first.")
    return principal


def require(permission: Permission) -> Callable[..., Awaitable[StaffPrincipal]]:
    async def check(principal: Annotated[StaffPrincipal, Depends(staff)]) -> StaffPrincipal:
        if not allowed(principal.member.role, permission):
            raise forbidden("missing_permission", "Your role doesn't allow this.")
        return principal

    check.__name__ = f"require_{permission.value}"
    return check


FirstFactorStaff = Annotated[StaffPrincipal, Depends(first_factor_staff)]
Staff = Annotated[StaffPrincipal, Depends(staff)]
