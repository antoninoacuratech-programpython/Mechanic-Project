"""Relatórios por perfil e consulta da auditoria."""

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.billing.tests.test_billing import make_order
from apps.core.audit import audit
from apps.mechanics.tests.factories import MechanicFactory
from apps.service_orders.models import OrderStatus, TaskStatus

pytestmark = pytest.mark.django_db


def report(name):
    return reverse(f"reports:report-{name}")


AUDIT = reverse("reports:audit-log-list")


@pytest.fixture
def delivered(oficina, mechanic_user):
    order = make_order(status=OrderStatus.ENTREGUE)
    order.completed_at = order.delivered_at = timezone.now()
    order.save()
    order.tasks.create(
        mechanic=mechanic_user.mechanic_profile,
        title="Revisão",
        status=TaskStatus.CONCLUIDA,
        worked_seconds=5400,
        finished_at=timezone.now(),
    )
    other = MechanicFactory()
    order.tasks.create(
        mechanic=other,
        title="Ajuda",
        status=TaskStatus.CONCLUIDA,
        worked_seconds=1800,
        finished_at=timezone.now(),
    )
    return order


def test_financial_report(as_role, delivered):
    cashier = as_role(Role.CASHIER)
    invoice = cashier.post(
        reverse("billing:invoice-list"), {"service_order": str(delivered.pk)}, format="json"
    ).json()
    cashier.post(
        reverse("billing:invoice-pay", kwargs={"pk": invoice["id"]}),
        {"amount": "4250", "method": "MULTICAIXA"},
        format="json",
    )

    body = cashier.get(report("financial")).json()

    assert body["invoices_issued"] == 1
    assert body["invoiced_total"] == "14250.00"
    assert body["invoices_without_fiscal_number"] == 1
    assert body["received_net"] == "4250.00"
    assert body["debts_total"] == "10000.00"


def test_orders_report(as_role, delivered):
    body = as_role(Role.RECEPTIONIST).get(report("orders")).json()

    assert body["delivered"] == 1
    assert body["delivered_total"] == "14250.00"
    assert body["completed"] == 1


def test_mechanic_sees_only_own_productivity(as_role, delivered):
    rows = as_role(Role.MECHANIC).get(report("productivity")).json()

    assert len(rows) == 1
    assert rows[0]["name"] == "Mecânico de Teste"
    assert rows[0]["hours_worked"] == 1.5
    assert rows[0]["labour"] == "9375.00"


def test_chief_sees_every_mechanic(as_role, delivered):
    rows = as_role(Role.WORKSHOP_CHIEF).get(report("productivity")).json()

    assert len(rows) == 2


def test_inventory_report(as_role, oficina):
    body = as_role(Role.WAREHOUSE).get(report("inventory")).json()

    assert body["stock_value"] == "0.00"
    assert body["top_consumed"] == []


@pytest.mark.parametrize(
    "role,name,allowed",
    [
        (Role.CASHIER, "orders", False),
        (Role.RECEPTIONIST, "financial", False),
        (Role.MECHANIC, "inventory", False),
        (Role.WAREHOUSE, "financial", False),
        (Role.MANAGER, "financial", True),
    ],
)
def test_reports_follow_the_role(as_role, oficina, role, name, allowed):
    assert (as_role(role).get(report(name)).status_code == 200) is allowed


def test_period_is_validated(as_role, oficina):
    client = as_role(Role.MANAGER)

    assert (
        client.get(report("orders"), {"from": "2026-05-01", "to": "2026-04-01"}).status_code == 400
    )
    assert (
        client.get(report("orders"), {"from": "2024-01-01", "to": "2026-01-01"}).status_code == 400
    )
    assert client.get(report("orders"), {"from": "ontem"}).status_code == 400


def test_audit_log_is_read_only_and_filtered(as_role, oficina):
    audit("invoice.issued", changes={"n": 1})
    audit("payment.received", changes={"n": 2})
    manager = as_role(Role.MANAGER)

    body = manager.get(AUDIT, {"action": "invoice."}).json()
    assert body["count"] == 1
    assert body["results"][0]["changes"] == {"n": 1}
    assert "payment.received" in manager.get(reverse("reports:audit-log-actions")).json()
    assert manager.delete(f"{AUDIT}{body['results'][0]['id']}/").status_code == 405
    assert as_role(Role.CASHIER).get(AUDIT).status_code == 403
