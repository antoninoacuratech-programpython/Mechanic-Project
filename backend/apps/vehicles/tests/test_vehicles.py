"""Veículos (Tarefa 3.2)."""

import pytest
from django.urls import reverse

from apps.accounts.models import Role
from apps.customers.tests.factories import CustomerFactory
from apps.vehicles.models import MileageReading, VehicleOwnership

from .factories import VehicleFactory

pytestmark = pytest.mark.django_db

LIST = reverse("vehicles:vehicle-list")


def url(vehicle, name="detail"):
    return reverse(f"vehicles:vehicle-{name}", kwargs={"pk": vehicle.pk})


def test_register_vehicle_normalizes_plate_and_records_owner_and_mileage(as_role):
    customer = CustomerFactory()

    response = as_role(Role.RECEPTIONIST).post(
        LIST,
        {
            "customer": str(customer.pk),
            "plate": " ld 12-34  ab ",
            "make": "Toyota",
            "model": "Hilux",
            "year": 2019,
            "fuel_type": "GASOLEO",
            "current_mileage": 85000,
        },
        format="json",
    )

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["plate"] == "LD 12-34 AB"
    assert body["customer"]["id"] == str(customer.pk)
    assert body["current_mileage"] == 85000
    assert VehicleOwnership.objects.get(vehicle_id=body["id"]).end_date is None
    assert MileageReading.objects.get(vehicle_id=body["id"]).value == 85000


def test_plate_is_unique_ignoring_format(as_role):
    VehicleFactory(plate="LD-12-34-AB")
    customer = CustomerFactory()

    response = as_role(Role.RECEPTIONIST).post(
        LIST, {"customer": str(customer.pk), "plate": "ld1234ab", "make": "Kia"}, format="json"
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "VEHICLE_PLATE_EXISTS"


def test_inactive_customer_cannot_receive_vehicle(as_role):
    customer = CustomerFactory(is_active=False)

    response = as_role(Role.RECEPTIONIST).post(
        LIST, {"customer": str(customer.pk), "plate": "LD-00-00-AA", "make": "Kia"}, format="json"
    )

    assert response.json()["error"]["code"] == "CUSTOMER_INACTIVE"


@pytest.mark.parametrize("year", [1850, 2100])
def test_invalid_year(as_role, year):
    customer = CustomerFactory()

    response = as_role(Role.RECEPTIONIST).post(
        LIST,
        {"customer": str(customer.pk), "plate": "LD-00-00-AA", "make": "Kia", "year": year},
        format="json",
    )

    assert response.status_code == 400
    assert "year" in response.json()["error"]["fields"]


def test_transfer_keeps_history(as_role):
    vehicle = VehicleFactory()
    VehicleOwnership.objects.create(
        vehicle=vehicle, customer=vehicle.customer, start_date="2024-01-01"
    )
    new_owner = CustomerFactory(name="Novo Dono")

    response = as_role(Role.RECEPTIONIST).post(
        url(vehicle, "transfer"), {"customer": str(new_owner.pk)}, format="json"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["customer"]["name"] == "Novo Dono"
    assert len(body["ownerships"]) == 2
    assert sum(1 for o in body["ownerships"] if o["end_date"] is None) == 1


def test_mechanic_cannot_transfer(as_role):
    vehicle = VehicleFactory()

    response = as_role(Role.MECHANIC).post(
        url(vehicle, "transfer"),
        {"customer": str(CustomerFactory().pk)},
        format="json",
    )

    assert response.status_code == 403


def test_mileage_decrease_requires_reason(as_role):
    vehicle = VehicleFactory(current_mileage=100000)
    client = as_role(Role.MECHANIC)

    refused = client.post(url(vehicle, "mileage"), {"value": 90000}, format="json")
    accepted = client.post(
        url(vehicle, "mileage"),
        {"value": 90000, "override_reason": "Painel substituído"},
        format="json",
    )
    history = client.get(url(vehicle, "mileage")).json()

    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "MILEAGE_DECREASE_REQUIRES_REASON"
    assert accepted.status_code == 201
    assert history[0]["override_reason"] == "Painel substituído"
    vehicle.refresh_from_db()
    assert vehicle.current_mileage == 90000


def test_mileage_increase_without_reason(as_role):
    vehicle = VehicleFactory(current_mileage=1000)

    response = as_role(Role.MECHANIC).post(url(vehicle, "mileage"), {"value": 1500}, format="json")

    assert response.status_code == 201


def test_edit_cannot_change_owner_or_mileage(as_role):
    vehicle = VehicleFactory(current_mileage=500)
    other = CustomerFactory()

    as_role(Role.RECEPTIONIST).patch(
        url(vehicle),
        {"customer": str(other.pk), "current_mileage": 1, "color": "Azul"},
        format="json",
    )

    vehicle.refresh_from_db()
    assert vehicle.customer_id != other.pk
    assert vehicle.current_mileage == 500
    assert vehicle.color == "Azul"


def test_filter_by_customer_and_search(as_role):
    ana = CustomerFactory(name="Ana")
    VehicleFactory(customer=ana, plate="LD-11-11-AA", make="Toyota")
    VehicleFactory(plate="LD-22-22-BB", make="Kia")
    client = as_role(Role.MECHANIC)

    by_customer = client.get(LIST, {"customer": str(ana.pk)}).json()["results"]
    by_plate = client.get(LIST, {"search": "22 22"}).json()["results"]

    assert [v["plate"] for v in by_customer] == ["LD-11-11-AA"]
    assert [v["make"] for v in by_plate] == ["Kia"]
