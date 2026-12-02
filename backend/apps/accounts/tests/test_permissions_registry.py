import pytest

from apps.accounts.models import Role
from apps.accounts.permissions_registry import (
    PERMISSIONS,
    has_permission,
    permissions_for_role,
)


def test_unknown_permission_fails_loudly():
    with pytest.raises(KeyError):
        has_permission(Role.ADMIN, "nao.existe")


def test_admin_holds_every_permission():
    assert permissions_for_role(Role.ADMIN) == sorted(PERMISSIONS)


def test_only_admin_manages_team():
    for code in ("users.view", "users.manage"):
        holders = {role for role in Role if has_permission(role, code)}
        assert holders == {Role.ADMIN}, code


def test_unknown_role_has_no_permissions():
    assert permissions_for_role("CUSTOMER") == []


def test_permissions_for_role_is_sorted():
    for role in Role:
        codes = permissions_for_role(role)
        assert codes == sorted(codes)


def test_every_permission_uses_known_roles():
    valid = set(Role.values)
    for code, roles in PERMISSIONS.items():
        assert roles, code
        assert roles <= valid, code
        assert "." in code, code
