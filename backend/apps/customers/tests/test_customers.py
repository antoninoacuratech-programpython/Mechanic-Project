"""Clientes (Tarefa 3.1)."""

import pytest
from django.urls import reverse

from apps.accounts import services as account_services
from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.core.models import AuditLog
from apps.core.phone import InvalidPhone, normalize_phone
from apps.customers.models import Customer
from apps.tenants.tests.factories import TenantFactory
from apps.vehicles.tests.factories import VehicleFactory

from .factories import CustomerFactory

LIST = reverse("customers:customer-list")
CONTACTS = reverse("customers:contact-list")


def detail(customer, name="detail"):
    return reverse(f"customers:customer-{name}", kwargs={"pk": customer.pk})


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("923 456 789", "+244923456789"),
        ("+244 923-456-789", "+244923456789"),
        ("00244923456789", "+244923456789"),
        ("222 555 666", "+244222555666"),
        ("+351 912 345 678", "+351912345678"),
        ("", ""),
    ],
)
def test_phone_normalization(raw, expected):
    assert normalize_phone(raw) == expected


def test_invalid_phone():
    with pytest.raises(InvalidPhone):
        normalize_phone("123")


@pytest.fixture
def company():
    return TenantFactory(trade_name="Auto Luanda")


@pytest.fixture
def as_role(company, client_for):
    def make(role):
        membership = account_services.add_membership(tenant=company, user=UserFactory(), role=role)
        return client_for(membership.user, membership)

    return make


@pytest.mark.django_db
def test_receptionist_registers_customer_with_normalized_phone(as_role, company):
    response = as_role(Role.RECEPTIONIST).post(
        LIST,
        {
            "name": "  Ana Silva ",
            "phone": "923 456 789",
            "nif": "001 234 567 LA 041",
            "email": "Ana@X.ao",
        },
        format="json",
    )

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["name"] == "Ana Silva"
    assert body["phone"] == "+244923456789"
    assert body["nif"] == "001234567LA041"
    assert body["email"] == "ana@x.ao"
    assert AuditLog.objects.filter(action="customer.created", tenant_id=company.pk).exists()


@pytest.mark.django_db
def test_duplicate_nif_is_blocked(as_role, company):
    CustomerFactory(tenant=company, nif="5000123")
    response = as_role(Role.RECEPTIONIST).post(
        LIST, {"name": "Outro", "nif": "5000 123"}, format="json"
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CUSTOMER_NIF_EXISTS"


@pytest.mark.django_db
def test_same_nif_allowed_in_another_company(as_role):
    CustomerFactory(tenant=TenantFactory(), nif="5000123")

    response = as_role(Role.RECEPTIONIST).post(LIST, {"name": "X", "nif": "5000123"}, format="json")

    assert response.status_code == 201


@pytest.mark.django_db
def test_duplicate_phone_requires_confirmation(as_role, company):
    existing = CustomerFactory(tenant=company, phone="+244923456789")
    client = as_role(Role.RECEPTIONIST)

    warned = client.post(LIST, {"name": "Filho", "phone": "923456789"}, format="json")
    confirmed = client.post(
        LIST, {"name": "Filho", "phone": "923456789", "confirm_duplicate": True}, format="json"
    )

    assert warned.status_code == 409
    assert warned.json()["error"]["code"] == "POSSIBLE_DUPLICATE_CUSTOMER"
    assert warned.json()["error"]["details"]["customer_id"] == str(existing.pk)
    assert confirmed.status_code == 201


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("term", "expected"),
    [
        ("ana", {"Ana Silva"}),
        ("923 456 789", {"Ana Silva"}),
        ("ld1234", {"Ana Silva"}),
        ("5007", {"Bruno"}),
    ],
)
def test_search_by_name_phone_plate_and_nif(as_role, company, term, expected):
    ana = CustomerFactory(tenant=company, name="Ana Silva", phone="+244923456789")
    CustomerFactory(tenant=company, name="Bruno", phone="+244911000000", nif="5007")
    VehicleFactory(tenant=company, customer=ana, plate="LD-12-34-AB")

    names = {
        c["name"] for c in as_role(Role.MECHANIC).get(LIST, {"search": term}).json()["results"]
    }

    assert names == expected


@pytest.mark.django_db
def test_list_has_vehicle_count_without_n_plus_one(as_role, company, django_assert_max_num_queries):
    client = as_role(Role.RECEPTIONIST)
    customer = CustomerFactory(tenant=company)
    VehicleFactory(tenant=company, customer=customer)
    with django_assert_max_num_queries(10) as small:
        first = client.get(LIST).json()
    for _ in range(5):
        VehicleFactory(tenant=company, customer=CustomerFactory(tenant=company))

    with django_assert_max_num_queries(len(small.captured_queries)):
        client.get(LIST)

    assert first["results"][0]["vehicle_count"] == 1


@pytest.mark.django_db
@pytest.mark.parametrize("role", [Role.MECHANIC, Role.FINANCE, Role.WORKSHOP_CHIEF])
def test_read_only_roles_cannot_create(as_role, role):
    response = as_role(role).post(LIST, {"name": "X"}, format="json")

    assert response.status_code == 403


@pytest.mark.django_db
def test_receptionist_cannot_deactivate_but_manager_can(as_role, company):
    customer = CustomerFactory(tenant=company)

    denied = as_role(Role.RECEPTIONIST).post(detail(customer, "deactivate"))
    allowed = as_role(Role.MANAGER).post(detail(customer, "deactivate"))

    assert denied.status_code == 403
    assert allowed.status_code == 200
    assert allowed.json()["is_active"] is False


@pytest.mark.django_db
def test_customer_never_deleted(as_role, company):
    customer = CustomerFactory(tenant=company)

    assert as_role(Role.OWNER).delete(detail(customer)).status_code == 405
    assert Customer.objects.filter(pk=customer.pk).exists()


@pytest.mark.django_db
def test_contacts_crud_and_detail(as_role, company):
    client = as_role(Role.RECEPTIONIST)
    customer = CustomerFactory(tenant=company, name="Frota Lda")

    created = client.post(
        CONTACTS,
        {"customer": str(customer.pk), "name": "Gestor", "phone": "912000000"},
        format="json",
    )
    detail_body = client.get(detail(customer)).json()
    removed = client.delete(
        reverse("customers:contact-detail", kwargs={"pk": created.json()["id"]})
    )

    assert created.status_code == 201
    assert created.json()["phone"] == "+244912000000"
    assert [c["name"] for c in detail_body["contacts"]] == ["Gestor"]
    assert removed.status_code == 204


@pytest.mark.django_db
def test_contact_cannot_point_to_other_company_customer(as_role):
    foreign = CustomerFactory(tenant=TenantFactory())

    response = as_role(Role.RECEPTIONIST).post(
        CONTACTS, {"customer": str(foreign.pk), "name": "Intruso"}, format="json"
    )

    assert response.status_code == 400
    assert "customer" in response.json()["error"]["fields"]


@pytest.mark.django_db
def test_invalid_phone_is_field_error(as_role):
    response = as_role(Role.RECEPTIONIST).post(LIST, {"name": "X", "phone": "12"}, format="json")

    assert response.status_code == 400
    assert "phone" in response.json()["error"]["fields"]
