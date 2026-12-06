"""Controlo de qualidade: checklist, aprovar/reprovar e segregação de funções."""

import pytest
from django.urls import reverse

from apps.accounts.models import Role, User
from apps.core.models import AuditLog
from apps.customers.tests.factories import CustomerFactory
from apps.mechanics.models import Mechanic
from apps.service_orders.models import OrderStatus, QualityCheck, ServiceOrder, TaskStatus
from apps.service_orders.services import QUALITY_CHECKLIST
from apps.vehicles.tests.factories import VehicleFactory

pytestmark = pytest.mark.django_db

ORDERS = reverse("service_orders:order-list")
TASKS = reverse("service_orders:task-list")


def url(pk, name="detail"):
    return reverse(f"service_orders:order-{name}", kwargs={"pk": pk})


def code(response):
    return response.json()["error"]["code"]


def answers(failed=()):
    return [{"label": label, "ok": label not in failed} for label in QUALITY_CHECKLIST]


@pytest.fixture
def order(as_role, mechanic_user):
    """OS em controlo de qualidade, trabalhada pelo mecânico de teste."""
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer, current_mileage=1_000)
    admin = as_role(Role.ADMIN)
    created = admin.post(
        ORDERS,
        {"customer": str(customer.pk), "vehicle": str(vehicle.pk), "mileage_in": 1_100},
        format="json",
    ).json()
    order = ServiceOrder.objects.get(pk=created["id"])
    order.status = OrderStatus.APROVADA
    order.save()
    admin.post(
        TASKS,
        {
            "service_order": created["id"],
            "mechanic": str(mechanic_user.mechanic_profile.pk),
            "title": "Revisão",
        },
        format="json",
    )
    order.tasks.update(status=TaskStatus.CONCLUIDA)
    order.status = OrderStatus.CONTROLO_QUALIDADE
    order.save()
    return created


def test_checklist_comes_from_the_backend(as_role):
    response = as_role(Role.MECHANIC).get(reverse("service_orders:order-quality-checklist"))

    assert response.json() == list(QUALITY_CHECKLIST)


def test_approval_concludes_the_order_and_records_the_inspection(as_role, order):
    response = as_role(Role.WORKSHOP_CHIEF).post(
        url(order["id"], "quality-check"),
        {"approve": True, "items": answers(), "road_test": True, "mileage_out": 1_115},
        format="json",
    )

    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["status"] == "CONCLUIDA"
    assert body["mileage_out"] == 1_115
    check = body["quality_checks"][-1]
    assert check["result"] == "APROVADO"
    assert check["road_test"] is True
    assert check["inspector"]
    assert len(check["items"]) == len(QUALITY_CHECKLIST)
    assert AuditLog.objects.filter(action="service_order.quality_checked").exists()


def test_failed_inspection_returns_to_execution_with_reason(as_role, order):
    failed = QUALITY_CHECKLIST[2]

    response = as_role(Role.WORKSHOP_CHIEF).post(
        url(order["id"], "quality-check"),
        {"approve": False, "items": answers(failed=[failed]), "notes": "Fuga no cárter"},
        format="json",
    )

    body = response.json()
    assert body["status"] == "EM_EXECUCAO"
    assert failed in body["history"][-1]["reason"]
    assert "Fuga no cárter" in body["history"][-1]["reason"]
    assert QualityCheck.objects.get().result == "REPROVADO"


def test_cannot_approve_with_non_conforming_items(as_role, order):
    response = as_role(Role.WORKSHOP_CHIEF).post(
        url(order["id"], "quality-check"),
        {"approve": True, "items": answers(failed=[QUALITY_CHECKLIST[0]]), "mileage_out": 1_200},
        format="json",
    )

    assert response.status_code == 400
    assert not QualityCheck.objects.exists()


def test_every_point_must_be_answered(as_role, order):
    response = as_role(Role.WORKSHOP_CHIEF).post(
        url(order["id"], "quality-check"),
        {"approve": True, "items": answers()[:-1], "mileage_out": 1_200},
        format="json",
    )

    assert response.status_code == 400
    assert "items" in response.json()["error"]["fields"]


def test_rejection_needs_a_reason(as_role, order):
    response = as_role(Role.WORKSHOP_CHIEF).post(
        url(order["id"], "quality-check"), {"approve": False, "items": answers()}, format="json"
    )

    assert response.status_code == 400


def test_who_worked_on_the_order_cannot_inspect_it(as_role, order):
    client = as_role(Role.WORKSHOP_CHIEF)
    chief = User.objects.get(role=Role.WORKSHOP_CHIEF)
    worker = Mechanic.objects.create(user=chief, full_name="Chefe que também repara")
    ServiceOrder.objects.get(pk=order["id"]).tasks.create(
        mechanic=worker, title="Ajuda", status=TaskStatus.CONCLUIDA
    )

    response = client.post(
        url(order["id"], "quality-check"),
        {"approve": True, "items": answers(), "mileage_out": 1_200},
        format="json",
    )

    assert response.status_code == 403
    assert code(response) == "SELF_INSPECTION_NOT_ALLOWED"


@pytest.mark.parametrize("role", [Role.MECHANIC, Role.RECEPTIONIST, Role.WAREHOUSE])
def test_only_quality_roles_inspect(as_role, order, role):
    response = as_role(role).post(
        url(order["id"], "quality-check"),
        {"approve": True, "items": answers(), "mileage_out": 1_200},
        format="json",
    )

    assert response.status_code == 403


def test_manual_exit_from_quality_control_is_closed(as_role, order):
    response = as_role(Role.ADMIN).post(
        url(order["id"], "transition"), {"to": "EM_EXECUCAO", "reason": "x"}, format="json"
    )

    assert code(response) == "INVALID_TRANSITION"


def test_only_orders_in_quality_control(as_role, order):
    client = as_role(Role.WORKSHOP_CHIEF)
    check = url(order["id"], "quality-check")
    client.post(check, {"approve": True, "items": answers(), "mileage_out": 1_200}, format="json")

    again = client.post(
        check, {"approve": True, "items": answers(), "mileage_out": 1_200}, format="json"
    )

    assert code(again) == "INVALID_TRANSITION"
