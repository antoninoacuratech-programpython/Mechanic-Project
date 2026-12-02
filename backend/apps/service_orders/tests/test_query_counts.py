"""Número de consultas de orçamentos e OS: não cresce com o número de linhas."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.customers.tests.factories import CustomerFactory
from apps.inventory import selectors as inventory_selectors
from apps.inventory import services as inventory
from apps.inventory.models import MovementType, StockMovement
from apps.inventory.tests.factories import PartFactory
from apps.mechanics.tests.factories import MechanicFactory
from apps.service_orders.models import (
    OrderStatus,
    ServiceOrderItem,
    ServiceOrderStatusHistory,
    TaskStatus,
)
from apps.vehicles.tests.factories import VehicleFactory

from .factories import CatalogItemFactory, ServiceOrderFactory, TaskFactory

pytestmark = pytest.mark.django_db

QUOTES = reverse("service_orders:quote-list")
ORDERS = reverse("service_orders:order-list")


def url(kind, pk, name="detail"):
    return reverse(f"service_orders:{kind}-{name}", kwargs={"pk": pk})


@pytest.fixture
def parties(oficina):
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer, current_mileage=10_000)
    return customer, vehicle


def stocked_parts(n: int, quantity=10):
    parts = [PartFactory() for _ in range(n)]
    with transaction.atomic():
        for part in parts:
            inventory.receive_stock(part=part, quantity=quantity, unit_cost=Decimal(1000))
    return parts


def quote_lines(n: int) -> list[dict]:
    """Metade linhas de peça, metade de serviço do catálogo (preço/descrição omitidos)."""
    parts = stocked_parts((n + 1) // 2)
    services = [CatalogItemFactory() for _ in range(n // 2)]
    return [{"item_type": "PART", "part": str(part.pk), "quantity": "2"} for part in parts] + [
        {"item_type": "LABOUR", "service_item": str(item.pk)} for item in services
    ]


# --- Criar orçamento ----------------------------------------------------------------


def create_quote(client, parties, lines):
    customer, vehicle = parties
    return client.post(
        QUOTES,
        {"customer": str(customer.pk), "vehicle": str(vehicle.pk), "items": lines},
    )


def test_quote_creation_queries_do_not_grow_with_lines(
    as_role, parties, django_assert_max_num_queries
):
    client = as_role(Role.ADMIN)
    lines_2, lines_10 = quote_lines(2), quote_lines(10)

    with CaptureQueriesContext(connection) as two:
        assert create_quote(client, parties, lines_2).status_code == 201
    with django_assert_max_num_queries(len(two)):
        response = create_quote(client, parties, lines_10)
    assert response.status_code == 201, response.content
    items = response.json()["items"]
    assert len(items) == 10
    assert all(item["description"] for item in items)


def test_quote_line_validation_errors_are_unchanged(as_role, parties):
    client = as_role(Role.ADMIN)
    inactive_part = PartFactory(is_active=False)
    inactive_service = CatalogItemFactory(is_active=False)
    response = create_quote(
        client,
        parties,
        [
            {"item_type": "LABOUR", "description": "Ok", "unit_price": "10"},
            {"item_type": "PART", "part": str(inactive_part.pk)},
            {"item_type": "LABOUR", "service_item": str(inactive_service.pk)},
            {"item_type": "PART", "part": "nao-e-um-uuid"},
        ],
    )
    assert response.status_code == 400
    body = str(response.json())
    assert body.count("Registo não encontrado.") == 2
    assert "part" in body and "service_item" in body


# --- Aplicar peças na OS ------------------------------------------------------------


def approved_order_with_parts(client, parties, n: int):
    """OS aprovada (pelo fluxo real) com `n` linhas de peça com stock."""
    customer, vehicle = parties
    order = client.post(
        ORDERS,
        {"customer": str(customer.pk), "vehicle": str(vehicle.pk), "mileage_in": 10_100},
    ).json()
    parts = stocked_parts(n)
    quote = client.post(
        QUOTES,
        {
            "service_order": order["id"],
            "items": [
                {"item_type": "PART", "part": str(part.pk), "quantity": "3"} for part in parts
            ],
        },
    ).json()
    client.post(url("quote", quote["id"], "send"))
    client.post(url("quote", quote["id"], "decide"), {"approve": True, "channel": "PRESENCIAL"})
    items = list(ServiceOrderItem.objects.filter(service_order_id=order["id"]))
    assert len(items) == n
    return order["id"], items, parts


def move_parts(client, order_id, items, action="issue-parts", quantity="2"):
    return client.post(
        url("order", order_id, action),
        {"lines": [{"item": str(item.pk), "quantity": quantity} for item in items]},
    )


def test_issue_and_return_parts_queries_do_not_grow_with_lines(
    as_role, parties, django_assert_max_num_queries
):
    client = as_role(Role.ADMIN)
    small_order, small_items, _ = approved_order_with_parts(client, parties, 1)
    big_order, big_items, parts = approved_order_with_parts(client, parties, 5)

    with CaptureQueriesContext(connection) as one_issue:
        assert move_parts(client, small_order, small_items).status_code == 200
    with django_assert_max_num_queries(len(one_issue)):
        response = move_parts(client, big_order, big_items)
    assert response.status_code == 200, response.content

    with CaptureQueriesContext(connection) as one_return:
        assert move_parts(client, small_order, small_items, "return-parts", "1").status_code == 200
    with django_assert_max_num_queries(len(one_return)):
        response = move_parts(client, big_order, big_items, "return-parts", "1")
    assert response.status_code == 200, response.content

    # Mesmo resultado: 10 − 2 + 1 em stock, devolução ao custo da saída.
    for part, item in zip(parts, big_items, strict=True):
        part.refresh_from_db()
        item.refresh_from_db()
        assert part.quantity == Decimal(9)
        assert inventory_selectors.movements_balance(part.id) == part.quantity
        assert item.issued_quantity == Decimal(1)
        back = StockMovement.objects.get(reference_id=item.pk, movement_type=MovementType.DEVOLUCAO)
        assert back.unit_cost == Decimal("1000.00")


def test_issue_parts_insufficient_stock_rolls_back_every_line(as_role, parties):
    client = as_role(Role.ADMIN)
    order_id, items, parts = approved_order_with_parts(client, parties, 3)
    with transaction.atomic():  # a última peça fica sem stock suficiente
        inventory.adjust_stock(part=parts[-1], delta=Decimal(-9), reason="Quebra")
    response = move_parts(client, order_id, items)
    assert response.json()["error"]["code"] == "INSUFFICIENT_STOCK"
    for part in parts[:-1]:
        part.refresh_from_db()
        assert part.quantity == Decimal(10)
    assert not ServiceOrderItem.objects.filter(pk__in=[i.pk for i in items]).exclude(
        issued_quantity=0
    )


# --- Detalhe da OS ------------------------------------------------------------------


def order_with_lines(parties, n: int):
    customer, vehicle = parties
    order = ServiceOrderFactory(customer=customer, vehicle=vehicle, status=OrderStatus.EM_EXECUCAO)
    parts = [PartFactory() for _ in range(n)]
    ServiceOrderItem.objects.bulk_create(
        [
            ServiceOrderItem(
                service_order=order,
                item_type="PART",
                part=part,
                description=part.name,
                quantity=1,
                unit_price=100,
                tax_rate=14,
                line_subtotal=100,
                line_tax=14,
                line_total=114,
                position=i,
            )
            for i, part in enumerate(parts)
        ]
    )
    for _i in range(n):
        TaskFactory(service_order=order, mechanic=MechanicFactory(), worked_seconds=3600)
        ServiceOrderStatusHistory.objects.create(service_order=order, to_status=order.status)
    return order


def test_order_detail_queries_do_not_grow_with_lines(
    as_role, parties, django_assert_max_num_queries
):
    client = as_role(Role.ADMIN)
    small, big = order_with_lines(parties, 2), order_with_lines(parties, 10)

    with CaptureQueriesContext(connection) as two:
        assert client.get(url("order", small.pk)).status_code == 200
    with django_assert_max_num_queries(len(two)):
        response = client.get(url("order", big.pk))
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == len(body["tasks"]) == 10
    assert body["worked_hours"] == "10.00"


def test_order_worked_hours_include_running_clock(as_role, parties):
    client = as_role(Role.ADMIN)
    order = order_with_lines(parties, 1)
    TaskFactory(
        service_order=order,
        status=TaskStatus.EM_CURSO,
        worked_seconds=1800,
        running_since=timezone.now() - timedelta(minutes=30),
    )
    assert client.get(url("order", order.pk)).json()["worked_hours"] == "2.00"


def test_mechanic_still_gets_404_on_write_actions_outside_scope(as_role, parties):
    admin, mechanic = as_role(Role.ADMIN), as_role(Role.MECHANIC)
    order_id, items, _ = approved_order_with_parts(admin, parties, 1)
    for action, body in (
        ("issue-parts", {"lines": [{"item": str(items[0].pk), "quantity": "1"}]}),
        ("transition", {"to": "EM_EXECUCAO"}),
    ):
        assert mechanic.post(url("order", order_id, action), body).status_code == 404
    assert mechanic.get(url("order", order_id)).status_code == 404
