"""The approved staff RBAC matrix (2026-12-19; Phase 4 adds the pause switches for operations), exactly."""

import pytest

from heloyu.modules.staff.models import StaffRole
from heloyu.modules.staff.permissions import ROLE_PERMISSIONS, Permission, allowed, permissions_for

P = Permission
APPROVED = {
    StaffRole.SUPPORT: {P.OVERVIEW, P.ACCOUNTS, P.SUPPORT},
    StaffRole.MODERATOR: {P.OVERVIEW, P.ACCOUNTS, P.SAFETY},
    StaffRole.OPERATIONS: {P.OVERVIEW, P.CATALOGUE, P.SWITCHES},
    StaffRole.ADMINISTRATOR: set(Permission),
}


def test_every_role_has_exactly_the_approved_permissions() -> None:
    assert set(ROLE_PERMISSIONS) == set(StaffRole)
    for role, expected in APPROVED.items():
        assert set(permissions_for(role)) == expected


@pytest.mark.parametrize("role", list(StaffRole))
@pytest.mark.parametrize("permission", list(Permission))
def test_allowed_follows_the_matrix(role: StaffRole, permission: Permission) -> None:
    assert allowed(role, permission) is (permission in APPROVED[role])


def test_only_administrators_manage_staff_and_read_the_audit_log() -> None:
    for role in StaffRole:
        expected = role == StaffRole.ADMINISTRATOR
        assert allowed(role, P.STAFF) is expected
        assert allowed(role, P.AUDIT) is expected


def test_only_operations_and_administrators_pause_matching_or_ai_help() -> None:
    for role in StaffRole:
        assert allowed(role, P.SWITCHES) is (role in (StaffRole.OPERATIONS, StaffRole.ADMINISTRATOR))


def test_an_unknown_role_has_no_permissions() -> None:
    assert permissions_for("owner") == frozenset()
    assert not allowed("owner", P.OVERVIEW)
