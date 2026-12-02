import pytest

from apps.accounts.models import Role
from apps.accounts.permissions_registry import (
    PERMISSIONS,
    has_permission,
    permissions_for_role,
)


def test_unknown_permission_fails_loudly():
    with pytest.raises(KeyError):
        has_permission(Role.OWNER, "nao.existe")


def test_customer_has_no_backoffice_permissions():
    assert permissions_for_role(Role.CUSTOMER) == []


def test_only_company_admins_manage_workshops():
    holders = {role for role in Role if has_permission(role, "workshops.manage")}

    assert holders == {Role.OWNER, Role.ADMIN}


def test_every_permission_uses_known_roles():
    valid = set(Role.values)
    for code, roles in PERMISSIONS.items():
        assert roles <= valid, code
        assert "." in code, code
