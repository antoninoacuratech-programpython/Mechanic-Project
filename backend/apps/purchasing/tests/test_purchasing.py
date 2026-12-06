"""Compras: fornecedores, pedido → aprovação (segregada) → recepção em stock."""

from decimal import Decimal

import pytest
from django.db import transaction
from django.urls import reverse

from apps.accounts.models import Role
from apps.core.models import AuditLog
from apps.inventory import services as inventory
from apps.inventory.models import ReferenceType, StockMovement
from apps.inventory.tests.factories import PartFactory
from apps.purchasing.models import Supplier
from apps.service_orders.models import PartRequest
from apps.service_orders.tests.test_order_parts import approved_order, setup  # noqa: F401

pytestmark = pytest.mark.django_db

SUPPLIERS = reverse("purchasing:supplier-list")
ORDERS = reverse("purchasing:purchase-order-list")
PART_REQUESTS = reverse("service_orders:part-request-list")


def po_url(pk, name="detail"):
    return reverse(f"purchasing:purchase-order-{name}", kwargs={"pk": pk})


def code(response):
    return response.json()["error"]["code"]


@pytest.fixture
def supplier():
    return Supplier.objects.create(name="Auto Peças Luanda", nif="5417000000")


@pytest.fixture
def part(oficina):
    part = PartFactory(name="Pastilhas de travão", sale_price=9000)
    with transaction.atomic():
        inventory.receive_stock(part=part, quantity=2, unit_cost=4000)
    return part


def draft(client, supplier, part, quantity="10", unit_cost="5000"):
    response = client.post(
        ORDERS,
        {
            "supplier": str(supplier.pk),
            "items": [{"part": str(part.pk), "quantity": quantity, "unit_cost": unit_cost}],
        },
        format="json",
    )
    assert response.status_code == 201, response.json()
    return response.json()


def approved(as_role, supplier, part, **kwargs):
    order = draft(as_role(Role.WAREHOUSE), supplier, part, **kwargs)
    as_role(Role.WAREHOUSE).post(po_url(order["id"], "submit"))
    response = as_role(Role.MANAGER).post(
        po_url(order["id"], "decide"), {"approve": True}, format="json"
    )
    assert response.status_code == 200, response.json()
    return response.json()


# --- Fornecedores --------------------------------------------------------------------


def test_warehouse_registers_suppliers_with_unique_nif(as_role):
    client = as_role(Role.WAREHOUSE)
    first = client.post(SUPPLIERS, {"name": "Fornecedor A", "nif": "123"}, format="json")
    same_nif = client.post(SUPPLIERS, {"name": "Fornecedor B", "nif": "123"}, format="json")
    no_nif = client.post(SUPPLIERS, {"name": "Fornecedor C"}, format="json")
    no_nif_again = client.post(SUPPLIERS, {"name": "Fornecedor D"}, format="json")

    assert first.status_code == 201
    assert code(same_nif) == "SUPPLIER_NIF_EXISTS"
    assert no_nif.status_code == no_nif_again.status_code == 201
    assert client.get(SUPPLIERS, {"search": "fornecedor a"}).json()["count"] == 1


@pytest.mark.parametrize("role", [Role.RECEPTIONIST, Role.MECHANIC, Role.CASHIER])
def test_other_roles_do_not_see_purchases(as_role, role):
    assert as_role(role).get(ORDERS).status_code == 403
    assert as_role(role).get(SUPPLIERS).status_code == 403


# --- Pedido e aprovação ----------------------------------------------------------------


def test_draft_computes_total_and_number(as_role, supplier, part):
    order = draft(as_role(Role.WAREHOUSE), supplier, part)

    assert order["number"].startswith("PC-")
    assert order["status"] == "RASCUNHO"
    assert order["total"] == "50000.00"
    assert order["items"][0]["part_name"] == "Pastilhas de travão"


def test_requester_cannot_approve_and_direction_approves(as_role, supplier, part):
    manager = as_role(Role.MANAGER)
    own = draft(manager, supplier, part)
    manager.post(po_url(own["id"], "submit"))

    self_approval = manager.post(po_url(own["id"], "decide"), {"approve": True}, format="json")
    by_admin = as_role(Role.ADMIN).post(
        po_url(own["id"], "decide"), {"approve": True}, format="json"
    )

    assert self_approval.status_code == 403
    assert code(self_approval) == "SELF_APPROVAL_NOT_ALLOWED"
    assert by_admin.json()["status"] == "APROVADO"
    assert by_admin.json()["decided_by"]


def test_warehouse_cannot_approve(as_role, supplier, part):
    order = draft(as_role(Role.WAREHOUSE), supplier, part)
    as_role(Role.WAREHOUSE).post(po_url(order["id"], "submit"))

    response = as_role(Role.WAREHOUSE).post(
        po_url(order["id"], "decide"), {"approve": True}, format="json"
    )

    assert response.status_code == 403


def test_rejection_needs_a_reason(as_role, supplier, part):
    order = draft(as_role(Role.WAREHOUSE), supplier, part)
    as_role(Role.WAREHOUSE).post(po_url(order["id"], "submit"))
    manager = as_role(Role.MANAGER)

    no_reason = manager.post(po_url(order["id"], "decide"), {"approve": False}, format="json")
    rejected = manager.post(
        po_url(order["id"], "decide"), {"approve": False, "note": "Caro demais"}, format="json"
    )

    assert no_reason.status_code == 400
    assert rejected.json()["status"] == "REJEITADO"


def test_only_drafts_are_edited(as_role, supplier, part):
    client = as_role(Role.WAREHOUSE)
    order = draft(client, supplier, part)
    edited = client.patch(
        po_url(order["id"]),
        {"items": [{"part": str(part.pk), "quantity": "4", "unit_cost": "5000"}]},
        format="json",
    )
    client.post(po_url(order["id"], "submit"))
    locked = client.patch(po_url(order["id"]), {"notes": "x"}, format="json")

    assert edited.json()["total"] == "20000.00"
    assert code(locked) == "INVALID_TRANSITION"


# --- Recepção ---------------------------------------------------------------------------


def test_partial_then_full_receipt_enters_stock(as_role, supplier, part):
    order = approved(as_role, supplier, part)
    item = order["items"][0]["id"]
    client = as_role(Role.WAREHOUSE)

    first = client.post(
        po_url(order["id"], "receive"),
        {"lines": [{"item": item, "quantity": "4"}], "supplier_document": "GR 123"},
        format="json",
    )
    assert first.status_code == 201, first.json()
    assert client.get(po_url(order["id"])).json()["status"] == "PARCIAL"

    too_much = client.post(
        po_url(order["id"], "receive"), {"lines": [{"item": item, "quantity": "7"}]}, format="json"
    )
    assert code(too_much) == "RECEIPT_QUANTITY_EXCEEDED"

    client.post(
        po_url(order["id"], "receive"),
        {"lines": [{"item": item, "quantity": "6", "unit_cost": "5500"}]},
        format="json",
    )
    detail = client.get(po_url(order["id"])).json()
    part.refresh_from_db()

    assert detail["status"] == "RECEBIDO"
    assert len(detail["receipts"]) == 2
    assert part.quantity == Decimal("12")
    # Custo médio por entrada: (2×4000 + 4×5000) / 6 = 4666,67; (6×4666,67 + 6×5500) / 12
    assert part.average_cost == Decimal("5083.34")
    assert (
        StockMovement.objects.filter(reference_type=ReferenceType.GOODS_RECEIPT_ITEM).count() == 2
    )
    assert AuditLog.objects.filter(action="purchase_order.received").exists()


def test_cannot_receive_before_approval(as_role, supplier, part):
    order = draft(as_role(Role.WAREHOUSE), supplier, part)

    response = as_role(Role.WAREHOUSE).post(
        po_url(order["id"], "receive"),
        {"lines": [{"item": order["items"][0]["id"], "quantity": "1"}]},
        format="json",
    )

    assert code(response) == "INVALID_TRANSITION"


def test_cancel_needs_reason_and_not_after_receipt(as_role, supplier, part):
    client = as_role(Role.WAREHOUSE)
    order = approved(as_role, supplier, part)
    client.post(
        po_url(order["id"], "receive"),
        {"lines": [{"item": order["items"][0]["id"], "quantity": "1"}]},
        format="json",
    )

    response = client.post(po_url(order["id"], "cancel"), {"reason": "Engano"}, format="json")

    assert code(response) == "INVALID_TRANSITION"


# --- Ligação aos pedidos de peças sem stock -------------------------------------------


@pytest.fixture
def waiting_request(as_role, setup):  # noqa: F811
    """Pedido de peças de 3 filtros sem stock (todo o stock reservado por outra OS)."""
    admin = as_role(Role.ADMIN)
    chief = as_role(Role.WORKSHOP_CHIEF)
    warehouse = as_role(Role.WAREHOUSE)
    other, other_line = approved_order(admin, setup, quantity="10")
    big = chief.post(
        PART_REQUESTS,
        {"service_order": other["id"], "item": other_line["id"], "quantity": "10"},
        format="json",
    ).json()
    warehouse.post(reverse("service_orders:part-request-reserve", kwargs={"pk": big["id"]}))
    order, line = approved_order(admin, setup, quantity="3")
    mine = chief.post(
        PART_REQUESTS,
        {"service_order": order["id"], "item": line["id"], "quantity": "3"},
        format="json",
    ).json()
    reserved = warehouse.post(
        reverse("service_orders:part-request-reserve", kwargs={"pk": mine["id"]})
    )
    assert reserved.json()["status"] == "SEM_STOCK"
    return mine


def test_purchase_from_waiting_requests_reserves_on_arrival(
    as_role,
    supplier,
    setup,  # noqa: F811
    waiting_request,
):
    warehouse = as_role(Role.WAREHOUSE)
    order = warehouse.post(
        ORDERS,
        {"supplier": str(supplier.pk), "part_requests": [waiting_request["id"]]},
        format="json",
    ).json()
    assert order["items"][0]["quantity"] == "3.000"
    assert order["items"][0]["part_requests"][0]["id"] == waiting_request["id"]

    again = warehouse.post(
        ORDERS,
        {"supplier": str(supplier.pk), "part_requests": [waiting_request["id"]]},
        format="json",
    )
    assert again.status_code == 400

    warehouse.post(po_url(order["id"], "submit"))
    as_role(Role.MANAGER).post(po_url(order["id"], "decide"), {"approve": True}, format="json")
    warehouse.post(
        po_url(order["id"], "receive"),
        {"lines": [{"item": order["items"][0]["id"], "quantity": "3"}]},
        format="json",
    )

    request = PartRequest.objects.get(pk=waiting_request["id"])
    assert request.status == "RESERVADO"
    listed = warehouse.get(PART_REQUESTS, {"status": "RESERVADO"}).json()["results"]
    assert any(r["purchase_order_number"] == order["number"] for r in listed)


def test_rejected_purchase_releases_requests(as_role, supplier, waiting_request):
    warehouse = as_role(Role.WAREHOUSE)
    order = warehouse.post(
        ORDERS,
        {"supplier": str(supplier.pk), "part_requests": [waiting_request["id"]]},
        format="json",
    ).json()
    warehouse.post(po_url(order["id"], "submit"))
    as_role(Role.MANAGER).post(
        po_url(order["id"], "decide"), {"approve": False, "note": "Outro fornecedor"}, format="json"
    )

    assert PartRequest.objects.get(pk=waiting_request["id"]).purchase_item is None


def test_empty_draft_cannot_be_submitted(as_role, supplier):
    client = as_role(Role.WAREHOUSE)
    order = client.post(ORDERS, {"supplier": str(supplier.pk)}, format="json").json()

    response = client.post(po_url(order["id"], "submit"))

    assert code(response) == "PURCHASE_EMPTY"
