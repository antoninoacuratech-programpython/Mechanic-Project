"""RH: remunerações com histórico, comissão repartida pelo tempo e folha do mês."""

from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.billing.tests.test_billing import make_order
from apps.core.models import AuditLog
from apps.hr.models import Compensation
from apps.hr.services import labour_by_mechanic
from apps.mechanics.tests.factories import MechanicFactory
from apps.service_orders.models import OrderStatus, TaskStatus

pytestmark = pytest.mark.django_db

COMPS = reverse("hr:compensation-list")
STAFF = reverse("hr:compensation-staff")
PAYROLL = reverse("hr:compensation-payroll")


def code(response):
    return response.json()["error"]["code"]


def delivered_order(oficina, workers):
    """OS entregue hoje com 10 000 + 2 500 Kz de mão-de-obra; `workers` = [(mecânico, s)]."""
    order = make_order(status=OrderStatus.ENTREGUE)
    order.delivered_at = timezone.now()
    order.save()
    for mechanic, seconds in workers:
        order.tasks.create(
            mechanic=mechanic,
            title="Trabalho",
            status=TaskStatus.CONCLUIDA,
            worked_seconds=seconds,
            finished_at=timezone.now(),
        )
    return order


def test_changes_are_new_records_and_history_is_kept(as_role, mechanic_user):
    manager = as_role(Role.MANAGER)
    first = manager.post(
        COMPS,
        {
            "user": str(mechanic_user.pk),
            "base_salary": "150000",
            "commission_rate": "5",
            "valid_from": "2026-01-01",
        },
        format="json",
    )
    assert first.status_code == 201, first.json()
    manager.post(
        COMPS,
        {
            "user": str(mechanic_user.pk),
            "base_salary": "180000",
            "commission_rate": "6",
            "valid_from": "2026-06-01",
        },
        format="json",
    )

    history = manager.get(COMPS, {"user": str(mechanic_user.pk)}).json()
    assert [c["base_salary"] for c in history["results"]] == ["180000.00", "150000.00"]
    staff = {p["email"]: p for p in manager.get(STAFF).json()}
    assert staff[mechanic_user.email]["current"]["base_salary"] == "180000.00"
    assert AuditLog.objects.filter(action="compensation.created").count() == 2


def test_same_start_date_is_refused(as_role, mechanic_user):
    manager = as_role(Role.MANAGER)
    body = {"user": str(mechanic_user.pk), "base_salary": "1", "valid_from": "2026-01-01"}
    manager.post(COMPS, body, format="json")

    assert code(manager.post(COMPS, body, format="json")) == "COMPENSATION_DATE_EXISTS"


def test_only_admin_sets_direction_pay(as_role):
    manager_client = as_role(Role.MANAGER)
    admin_client = as_role(Role.ADMIN)
    manager = User.objects.get(role=Role.MANAGER)
    body = {"user": str(manager.pk), "base_salary": "500000", "valid_from": "2026-01-01"}

    assert code(manager_client.post(COMPS, body, format="json")) == "ROLE_NOT_ALLOWED"
    assert admin_client.post(COMPS, body, format="json").status_code == 201


def test_mechanic_without_access_gets_own_record(as_role, oficina):
    mechanic = MechanicFactory()
    response = as_role(Role.ADMIN).post(
        COMPS,
        {"mechanic": str(mechanic.pk), "base_salary": "90000", "valid_from": "2026-01-01"},
        format="json",
    )

    assert response.json()["person"] == mechanic.full_name
    assert Compensation.objects.get().mechanic == mechanic


def test_labour_is_split_by_worked_time(oficina):
    a, b = MechanicFactory(), MechanicFactory()
    delivered_order(oficina, [(a, 3600), (b, 1200)])
    today = timezone.localdate()

    labour = labour_by_mechanic(today, today)

    assert labour[str(a.pk)]["labour"] == Decimal("9375.00")
    assert labour[str(b.pk)]["labour"] == Decimal("3125.00")


def test_without_time_the_split_is_equal(oficina):
    a, b = MechanicFactory(), MechanicFactory()
    delivered_order(oficina, [(a, 0), (b, 0)])
    today = timezone.localdate()

    assert labour_by_mechanic(today, today)[str(a.pk)]["labour"] == Decimal("6250.00")


def test_payroll_adds_commission_to_base_salary(as_role, mechanic_user, oficina):
    mechanic = mechanic_user.mechanic_profile
    delivered_order(oficina, [(mechanic, 100)])
    admin = as_role(Role.ADMIN)
    admin.post(
        COMPS,
        {
            "user": str(mechanic_user.pk),
            "base_salary": "150000",
            "commission_rate": "10",
            "valid_from": "2026-01-01",
        },
        format="json",
    )
    month = timezone.localdate().strftime("%Y-%m")

    body = admin.get(PAYROLL, {"month": month}).json()

    row = body["rows"][0]
    assert row["labour"] == "12500.00"
    assert row["commission"] == "1250.00"
    assert row["total"] == "151250.00"
    assert body["total"] == "151250.00"


@pytest.mark.parametrize("role", [Role.WORKSHOP_CHIEF, Role.CASHIER, Role.MECHANIC])
def test_hr_is_for_direction_only(as_role, role):
    assert as_role(role).get(STAFF).status_code == 403
