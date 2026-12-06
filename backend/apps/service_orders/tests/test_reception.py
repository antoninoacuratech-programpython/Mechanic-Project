"""Recepção do veículo: reclamação, estado, fotografias e validação."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import Role
from apps.core.models import AuditLog
from apps.customers.tests.factories import CustomerFactory
from apps.service_orders.models import ReceptionPhoto
from apps.vehicles.tests.factories import VehicleFactory

pytestmark = pytest.mark.django_db

ORDERS = reverse("service_orders:order-list")
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def url(order_id, name="detail"):
    return reverse(f"service_orders:order-{name}", kwargs={"pk": order_id})


def photo_url(photo_id, name="detail"):
    return reverse(f"service_orders:reception-photo-{name}", kwargs={"pk": photo_id})


def code(response):
    return response.json()["error"]["code"]


def jpeg(name="frente.jpg"):
    return SimpleUploadedFile(name, JPEG, content_type="image/jpeg")


@pytest.fixture
def order(as_role):
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer, current_mileage=10_000)
    response = as_role(Role.RECEPTIONIST).post(
        ORDERS,
        {
            "customer": str(customer.pk),
            "vehicle": str(vehicle.pk),
            "mileage_in": 10_200,
            "customer_complaint": "Barulho ao travar",
            "fuel_level": "HALF",
            "condition_notes": "Risco na porta traseira esquerda",
            "belongings": "Cadeira de criança",
        },
        format="json",
    )
    assert response.status_code == 201, response.json()
    return response.json()


def test_reception_records_complaint_and_vehicle_state(order):
    assert order["customer_complaint"] == "Barulho ao travar"
    assert order["fuel_level"] == "HALF"
    assert order["fuel_level_label"] == "1/2"
    assert order["condition_notes"] == "Risco na porta traseira esquerda"
    assert order["belongings"] == "Cadeira de criança"
    assert order["reception_validated_at"] is None
    assert order["reception_photos"] == []


def test_photos_are_added_viewed_and_removed_before_validation(as_role, order):
    client = as_role(Role.RECEPTIONIST)

    uploaded = client.post(
        url(order["id"], "reception-photos"),
        {"file": jpeg(), "caption": "Frente"},
        format="multipart",
    )
    assert uploaded.status_code == 201, uploaded.json()
    photo = uploaded.json()
    assert photo["caption"] == "Frente"

    content = client.get(photo_url(photo["id"], "content"))
    assert content.status_code == 200
    assert content["Content-Type"] == "image/jpeg"

    detail = client.get(url(order["id"])).json()
    assert [p["id"] for p in detail["reception_photos"]] == [photo["id"]]

    assert client.delete(photo_url(photo["id"])).status_code == 204
    assert not ReceptionPhoto.objects.exists()


def test_validation_locks_reception_data_and_photos(as_role, order):
    client = as_role(Role.RECEPTIONIST)
    photo = client.post(
        url(order["id"], "reception-photos"), {"file": jpeg()}, format="multipart"
    ).json()

    validated = client.post(url(order["id"], "validate-reception"))
    assert validated.status_code == 200, validated.json()
    body = validated.json()
    assert body["reception_validated_at"] is not None
    assert body["reception_validated_by"]
    assert AuditLog.objects.filter(action="service_order.reception_validated").exists()

    edit = client.patch(url(order["id"]), {"customer_complaint": "Outra"}, format="json")
    upload = client.post(url(order["id"], "reception-photos"), {"file": jpeg()}, format="multipart")
    removal = client.delete(photo_url(photo["id"]))
    again = client.post(url(order["id"], "validate-reception"))

    assert code(edit) == "RECEPTION_VALIDATED"
    assert code(upload) == "RECEPTION_VALIDATED"
    assert code(removal) == "RECEPTION_VALIDATED"
    assert code(again) == "RECEPTION_VALIDATED"
    assert ReceptionPhoto.objects.count() == 1


def test_other_order_data_stays_editable_after_validation(as_role, order):
    as_role(Role.RECEPTIONIST).post(url(order["id"], "validate-reception"))

    response = as_role(Role.WORKSHOP_CHIEF).patch(
        url(order["id"]), {"priority": "ALTA", "internal_notes": "Prioritário"}, format="json"
    )

    assert response.status_code == 200, response.json()
    assert response.json()["priority"] == "ALTA"


def test_validation_requires_the_complaint(as_role):
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer, current_mileage=1_000)
    client = as_role(Role.RECEPTIONIST)
    order = client.post(
        ORDERS,
        {"customer": str(customer.pk), "vehicle": str(vehicle.pk), "mileage_in": 1_100},
        format="json",
    ).json()

    response = client.post(url(order["id"], "validate-reception"))

    assert response.status_code == 400
    assert "customer_complaint" in response.json()["error"]["fields"]


@pytest.mark.parametrize("role", [Role.MECHANIC, Role.WAREHOUSE, Role.CASHIER])
def test_only_reception_roles_validate_or_add_photos(as_role, order, role):
    client = as_role(role)

    validate = client.post(url(order["id"], "validate-reception"))
    upload = client.post(url(order["id"], "reception-photos"), {"file": jpeg()}, format="multipart")

    # O Mecânico não vê OS onde não trabalha (404); os outros vêem-na, mas não a alteram.
    assert validate.status_code in (403, 404)
    assert upload.status_code in (403, 404)
    assert not ReceptionPhoto.objects.exists()
