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


def holders(code):
    return {role for role in Role if has_permission(role, code)}


def test_direction_manages_team():
    assert holders("users.manage") == {Role.ADMIN, Role.MANAGER}


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        # A Recepção consulta diagnósticos, mas não os altera.
        ("diagnostics.manage", {Role.ADMIN, Role.MANAGER, Role.WORKSHOP_CHIEF, Role.MECHANIC}),
        # O Mecânico não vê nem cria orçamentos.
        ("quotes.manage", {Role.ADMIN, Role.MANAGER, Role.RECEPTIONIST}),
        ("quotes.decide", {Role.ADMIN, Role.MANAGER, Role.RECEPTIONIST}),
        # O Chefe distribui as tarefas e aprova o controlo de qualidade.
        ("tasks.manage", {Role.ADMIN, Role.MANAGER, Role.WORKSHOP_CHIEF}),
        ("service_orders.quality", {Role.ADMIN, Role.MANAGER, Role.WORKSHOP_CHIEF}),
        ("service_orders.cancel", {Role.ADMIN, Role.MANAGER}),
        # O Armazém dá saída de peças e vê custos de aquisição.
        ("inventory.issue", {Role.ADMIN, Role.MANAGER, Role.WAREHOUSE}),
        ("inventory.cost", {Role.ADMIN, Role.MANAGER, Role.WAREHOUSE}),
        ("catalog.manage", {Role.ADMIN, Role.MANAGER}),
        ("oficina.change", {Role.ADMIN}),
    ],
)
def test_matrix(code, expected):
    assert holders(code) == expected


def test_mechanic_has_no_access_to_quotes_or_customers():
    for code in ("quotes.view", "customers.view"):
        assert not has_permission(Role.MECHANIC, code), code


def test_warehouse_and_cashier_do_not_touch_service_orders():
    for role in (Role.WAREHOUSE, Role.CASHIER):
        assert has_permission(role, "service_orders.view")
        for code in ("service_orders.manage", "service_orders.execute", "tasks.work"):
            assert not has_permission(role, code), (role, code)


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
