"""Peças em orçamentos e OS com saída/devolução de stock (RF-SOR-10)."""

from decimal import Decimal

import pytest
from django.db import transaction
from django.urls import reverse

from apps.accounts import services as account_services
from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.customers.tests.factories import CustomerFactory
from apps.inventory import services as inventory
from apps.inventory.models import MovementType, ReferenceType, StockLevel, StockMovement
from apps.inventory.tests.factories import PartFactory
from apps.mechanics.tests.factories import MechanicFactory
from apps.service_orders.models import ServiceOrderItem
from apps.tenants.tests.factories import TenantFactory
from apps.vehicles.tests.factories import VehicleFactory
from apps.workshops.tests.factories import WorkshopFactory

pytestmark = pytest.mark.django_db

QUOTES = reverse("service_orders:quote-list")
ORDERS = reverse("service_orders:order-list")
TASKS = reverse("service_orders:task-list")


def code(response):
    return response.json()["error"]["code"]


def url(kind, pk, name="detail"):
    return reverse(f"service_orders:{kind}-{name}", kwargs={"pk": pk})


@pytest.fixture
def company():
    tenant = TenantFactory()
    tenant.settings.default_vat_rate = Decimal("14.00")
    tenant.settings.save()
    return tenant


@pytest.fixture
def setup(company):
    workshop = WorkshopFactory(tenant=company, code="TAL")
    customer = CustomerFactory(tenant=company)
    vehicle = VehicleFactory(tenant=company, customer=customer, current_mileage=10_000)
    part = PartFactory(tenant=company, name="Filtro de óleo", sale_price=5500)
    with transaction.atomic():
        inventory.receive_stock(part=part, workshop=workshop, quantity=10, unit_cost=3000)
    return {"workshop": workshop, "customer": customer, "vehicle": vehicle, "part": part}


@pytest.fixture
def as_role(company, client_for):
    def make(role, user=None):
        membership = account_services.add_membership(
            tenant=company, user=user or UserFactory(), role=role, all_workshops=True
        )
        return client_for(membership.user, membership)

    return make


def stock(setup):
    return StockLevel.objects.get(part=setup["part"], workshop=setup["workshop"]).quantity


def approved_order(client, setup, quantity="3"):
    """OS aprovada com uma linha de peça do stock e uma de mão-de-obra."""
    order = client.post(
        ORDERS,
        {
            "workshop": str(setup["workshop"].pk),
            "customer": str(setup["customer"].pk),
            "vehicle": str(setup["vehicle"].pk),
            "mileage_in": 10_100,
        },
    ).json()
    quote = client.post(
        QUOTES,
        {
            "service_order": order["id"],
            "items": [
                {"item_type": "PART", "part": str(setup["part"].pk), "quantity": quantity},
                {"item_type": "LABOUR", "description": "Mudança de óleo", "unit_price": "4000"},
            ],
        },
    ).json()
    client.post(url("quote", quote["id"], "send"))
    client.post(url("quote", quote["id"], "decide"), {"approve": True, "channel": "PRESENCIAL"})
    detail = client.get(url("order", order["id"])).json()
    part_line = next(i for i in detail["items"] if i["item_type"] == "PART")
    return detail, part_line


def test_part_fills_description_and_sale_price(as_role, setup):
    client = as_role(Role.OWNER)
    detail, line = approved_order(client, setup)
    assert line["description"] == "Filtro de óleo"
    assert line["unit_price"] == "5500.00"
    assert line["part"] == str(setup["part"].pk)
    assert line["issued_quantity"] == "0.00"
    assert detail["status"] == "APROVADA"


def test_part_only_on_part_lines(as_role, setup):
    client = as_role(Role.OWNER)
    response = client.post(
        QUOTES,
        {
            "workshop": str(setup["workshop"].pk),
            "customer": str(setup["customer"].pk),
            "vehicle": str(setup["vehicle"].pk),
            "items": [{"item_type": "LABOUR", "part": str(setup["part"].pk), "unit_price": "1"}],
        },
    )
    assert response.status_code == 400


def test_issue_and_return_parts_move_stock(as_role, setup):
    client = as_role(Role.OWNER)
    detail, line = approved_order(client, setup)
    issue = url("order", detail["id"], "issue-parts")

    issued = client.post(issue, {"lines": [{"item": line["id"], "quantity": "2"}]})
    assert issued.status_code == 200, issued.content
    assert stock(setup) == Decimal("8")
    movement = StockMovement.objects.get(movement_type=MovementType.SAIDA)
    assert movement.reference_type == ReferenceType.SERVICE_ORDER_ITEM
    assert str(movement.reference_id) == line["id"]
    assert movement.unit_cost == Decimal("3000.00")

    # Nunca mais do que o aprovado: o trabalho adicional precisa de novo orçamento.
    too_much = client.post(issue, {"lines": [{"item": line["id"], "quantity": "2"}]})
    assert code(too_much) == "PART_QUANTITY_EXCEEDED"
    assert stock(setup) == Decimal("8")

    returned = client.post(
        url("order", detail["id"], "return-parts"),
        {"lines": [{"item": line["id"], "quantity": "1"}]},
    )
    assert returned.status_code == 200
    assert stock(setup) == Decimal("9")
    assert ServiceOrderItem.objects.get(pk=line["id"]).issued_quantity == Decimal("1")
    back = StockMovement.objects.get(movement_type=MovementType.DEVOLUCAO)
    assert back.unit_cost == Decimal("3000.00")

    over_return = client.post(
        url("order", detail["id"], "return-parts"),
        {"lines": [{"item": line["id"], "quantity": "5"}]},
    )
    assert code(over_return) == "PART_QUANTITY_EXCEEDED"


def test_insufficient_stock_is_refused_without_changes(as_role, setup):
    client = as_role(Role.OWNER)
    detail, line = approved_order(client, setup, quantity="12")
    response = client.post(
        url("order", detail["id"], "issue-parts"),
        {"lines": [{"item": line["id"], "quantity": "12"}]},
    )
    assert code(response) == "INSUFFICIENT_STOCK"
    assert stock(setup) == Decimal("10")
    assert ServiceOrderItem.objects.get(pk=line["id"]).issued_quantity == 0


def test_labour_line_cannot_be_issued(as_role, setup):
    client = as_role(Role.OWNER)
    detail, _ = approved_order(client, setup)
    labour = next(i for i in detail["items"] if i["item_type"] == "LABOUR")
    response = client.post(
        url("order", detail["id"], "issue-parts"),
        {"lines": [{"item": labour["id"], "quantity": "1"}]},
    )
    assert response.status_code == 400


def test_cancel_blocked_while_parts_are_issued(as_role, setup):
    client = as_role(Role.OWNER)
    detail, line = approved_order(client, setup)
    client.post(
        url("order", detail["id"], "issue-parts"),
        {"lines": [{"item": line["id"], "quantity": "3"}]},
    )
    cancel = {"to": "CANCELADA", "reason": "Cliente desistiu"}
    refused = client.post(url("order", detail["id"], "transition"), cancel)
    assert code(refused) == "ORDER_HAS_ISSUED_PARTS"

    client.post(
        url("order", detail["id"], "return-parts"),
        {"lines": [{"item": line["id"], "quantity": "3"}]},
    )
    assert stock(setup) == Decimal("10")
    assert client.post(url("order", detail["id"], "transition"), cancel).status_code == 200


def test_parts_only_while_order_in_progress(as_role, setup):
    client = as_role(Role.OWNER)
    order = client.post(
        ORDERS,
        {
            "workshop": str(setup["workshop"].pk),
            "customer": str(setup["customer"].pk),
            "vehicle": str(setup["vehicle"].pk),
            "mileage_in": 10_100,
        },
    ).json()
    response = client.post(
        url("order", order["id"], "issue-parts"),
        {"lines": [{"item": order["id"], "quantity": "1"}]},
    )
    assert code(response) == "ORDER_NOT_IN_PROGRESS"


def test_mechanic_issues_parts_on_own_order_but_reception_cannot(as_role, company, setup):
    owner = as_role(Role.OWNER)
    detail, line = approved_order(owner, setup)
    mechanic_user = UserFactory()
    mechanic = MechanicFactory(tenant=company, workshop=setup["workshop"], user=mechanic_user)
    owner.post(
        TASKS,
        {"service_order": detail["id"], "mechanic": str(mechanic.pk), "title": "Mudar filtro"},
    )
    body = {"lines": [{"item": line["id"], "quantity": "1"}]}

    reception = as_role(Role.RECEPTIONIST)
    assert reception.post(url("order", detail["id"], "issue-parts"), body).status_code == 403

    as_mechanic = as_role(Role.MECHANIC, user=mechanic_user)
    assert as_mechanic.post(url("order", detail["id"], "issue-parts"), body).status_code == 200
    assert stock(setup) == Decimal("9")


def test_order_part_movements_are_corrected_in_the_order(as_role, setup):
    client = as_role(Role.OWNER)
    detail, line = approved_order(client, setup)
    client.post(
        url("order", detail["id"], "issue-parts"),
        {"lines": [{"item": line["id"], "quantity": "1"}]},
    )
    movement = StockMovement.objects.get(movement_type=MovementType.SAIDA)
    response = client.post(
        reverse("inventory:movement-reverse", kwargs={"pk": movement.pk}), {"reason": "Engano"}
    )
    assert code(response) == "MOVEMENT_NOT_REVERSIBLE"
