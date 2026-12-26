"""The approved staff RBAC matrix (2026-12-19). No role sees date of birth, gender or Hidden profile lines:
no admin response carries them, whatever the permission."""

import enum

from heloyu.modules.staff.models import StaffRole


class Permission(enum.StrEnum):
    OVERVIEW = "overview"  # health and aggregate statistics
    ACCOUNTS = "accounts"  # account status and contact address
    SUPPORT = "support"  # support requests
    SAFETY = "safety"  # reports, cases, appeals and restrictions
    CATALOGUE = "catalogue"  # languages, waiting lists, universities and invites
    STAFF = "staff"  # staff accounts
    AUDIT = "audit"  # the audit log
    SWITCHES = "switches"  # pausing matching or AI help for everyone (Phase 4.7)


ROLE_PERMISSIONS: dict[StaffRole, frozenset[Permission]] = {
    StaffRole.SUPPORT: frozenset({Permission.OVERVIEW, Permission.ACCOUNTS, Permission.SUPPORT}),
    StaffRole.MODERATOR: frozenset({Permission.OVERVIEW, Permission.ACCOUNTS, Permission.SAFETY}),
    StaffRole.OPERATIONS: frozenset({Permission.OVERVIEW, Permission.CATALOGUE, Permission.SWITCHES}),
    StaffRole.ADMINISTRATOR: frozenset(Permission),
}


def permissions_for(role: str) -> frozenset[Permission]:
    try:
        return ROLE_PERMISSIONS[StaffRole(role)]
    except ValueError:
        return frozenset()


def allowed(role: str, permission: Permission) -> bool:
    return permission in permissions_for(role)
