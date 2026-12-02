"""Âmbito por perfil: o Mecânico só actua sobre o seu trabalho, não decide preços
e não vê custos internos das peças."""

import pytest
from django.urls import reverse

from apps.accounts.models import Role
from apps.appointments.models import AppointmentStatus
from apps.appointments.tests.factories import AppointmentFactory
from apps.customers.tests.factories import CustomerFactory
from apps.diagnostics import services as diagnostic_services
from apps.inventory.tests.factories import PartFactory
from apps.mechanics.tests.factories import MechanicFactory
from apps.service_orders.models import Quote
from apps.service_orders.tests.factories import ServiceOrderFactory
from apps.vehicles.tests.factories import VehicleFactory

pytestmark = pytest.mark.django_db

QUOTES = reverse("service_orders:quote-list")
DIAGNOSTICS = reverse("diagnostics:diagnostic-list")
PARTS = reverse("inventory:part-list")
MOVEMENTS = reverse("inventory:movement-list")
FREE_LINE = {
    "item_type": "LABOUR",
    "description": "Mão-de-obra",
    "quantity": "1",
    "unit_price": "1000",
}


@pytest.fixture(autouse=True)
def _vat(oficina):
    """Os orçamentos exigem IVA configurado na oficina."""
    return oficina


@pytest.fixture
def own_order(mechanic_user):
    return ServiceOrderFactory(responsible=mechanic_user.mechanic_profile)


@pytest.fixture
def other_order():
    return ServiceOrderFactory(responsible=MechanicFactory())


# --- Orçamentos -------------------------------------------------------------------


def test_mechanic_quotes_own_order(as_role, own_order):
    response = as_role(Role.MECHANIC).post(
        QUOTES, {"service_order": str(own_order.pk), "items": [FREE_LINE]}, format="json"
    )
    assert response.status_code == 201, response.json()


def test_mechanic_cannot_quote_colleague_order(as_role, other_order):
    response = as_role(Role.MECHANIC).post(
        QUOTES, {"service_order": str(other_order.pk), "items": [FREE_LINE]}, format="json"
    )
    assert response.status_code == 400
    assert "service_order" in response.json()["error"]["fields"]
    assert not Quote.objects.exists()


def test_mechanic_cannot_quote_without_order_or_diagnostic(as_role):
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer)
    response = as_role(Role.MECHANIC).post(
        QUOTES,
        {"customer": str(customer.pk), "vehicle": str(vehicle.pk), "items": [FREE_LINE]},
        format="json",
    )
    assert response.status_code == 403


def test_mechanic_cannot_give_discounts(as_role, own_order):
    line = {**FREE_LINE, "discount": "500"}
    response = as_role(Role.MECHANIC).post(
        QUOTES, {"service_order": str(own_order.pk), "items": [line]}, format="json"
    )
    assert response.status_code == 403
    assert not Quote.objects.exists()


def test_receptionist_may_give_discounts(as_role, other_order):
    line = {**FREE_LINE, "discount": "500"}
    response = as_role(Role.RECEPTIONIST).post(
        QUOTES, {"service_order": str(other_order.pk), "items": [line]}, format="json"
    )
    assert response.status_code == 201, response.json()


# --- Diagnósticos -----------------------------------------------------------------


def test_mechanic_cannot_diagnose_colleague_appointment(as_role):
    diagnostic_services.ensure_default_template()
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer, current_mileage=10_000)
    appointment = AppointmentFactory(
        customer=customer,
        vehicle=vehicle,
        assigned_mechanic=MechanicFactory(),
        status=AppointmentStatus.CONFIRMADO,
    )
    response = as_role(Role.MECHANIC).post(
        DIAGNOSTICS,
        {"appointment": str(appointment.pk), "mileage_in": 10_500, "customer_complaint": "x"},
        format="json",
    )
    assert response.status_code == 400
    assert "appointment" in response.json()["error"]["fields"]


# --- Custos das peças -------------------------------------------------------------


@pytest.mark.parametrize(
    ("role", "visible"),
    [(Role.ADMIN, True), (Role.RECEPTIONIST, False), (Role.MECHANIC, False)],
)
def test_part_costs_only_for_admin(as_role, role, visible):
    from apps.inventory import services as inventory

    part = PartFactory()
    inventory.receive_stock(part=part, quantity=5, unit_cost=1000)
    client = as_role(role)

    listed = client.get(PARTS).json()["results"][0]
    detail = client.get(reverse("inventory:part-detail", kwargs={"pk": part.pk})).json()
    movement = client.get(MOVEMENTS).json()["results"][0]

    assert ("average_cost" in listed) is visible
    assert ("average_cost" in detail) is visible
    assert ("unit_cost" in movement) is visible
    assert "sale_price" in listed  # o preço de venda continua visível para todos
