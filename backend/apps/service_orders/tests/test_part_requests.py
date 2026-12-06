"""Pedidos de peças: Mecânico pede → Chefe valida → Armazém reserva e entrega."""

import pytest
from django.urls import reverse

from apps.accounts.models import Role
from apps.core.models import AuditLog
from apps.inventory.models import StockMovement
from apps.service_orders.models import PartRequest
from apps.service_orders.tests.test_order_parts import approved_order, setup, stock, url  # noqa: F401

pytestmark = pytest.mark.django_db

REQUESTS = reverse("service_orders:part-request-list")
TASKS = reverse("service_orders:task-list")


def req_url(pk, name="detail"):
    return reverse(f"service_orders:part-request-{name}", kwargs={"pk": pk})


def code(response):
    return response.json()["error"]["code"]


@pytest.fixture
def order(as_role, setup, mechanic_user):  # noqa: F811
    """OS aprovada (3 filtros) com uma tarefa do mecânico, que assim a vê."""
    detail, line = approved_order(as_role(Role.ADMIN), setup)
    task = as_role(Role.WORKSHOP_CHIEF).post(
        TASKS,
        {
            "service_order": detail["id"],
            "mechanic": str(mechanic_user.mechanic_profile.pk),
            "title": "Mudança de óleo",
        },
        format="json",
    )
    assert task.status_code == 201, task.json()
    return {"id": detail["id"], "line": line, "task": task.json()["id"]}


def ask(client, order, quantity="2", **extra):
    return client.post(
        REQUESTS,
        {
            "service_order": order["id"],
            "item": order["line"]["id"],
            "task": order["task"],
            "quantity": quantity,
            **extra,
        },
        format="json",
    )


def test_full_flow_request_validate_reserve_deliver(as_role, setup, order):  # noqa: F811
    created = ask(as_role(Role.MECHANIC), order, note="Para a tarefa de hoje")
    assert created.status_code == 201, created.json()
    body = created.json()
    assert body["status"] == "PENDENTE"
    assert body["description"] == "Filtro de óleo"
    assert body["task_title"] == "Mudança de óleo"

    validated = as_role(Role.WORKSHOP_CHIEF).post(
        req_url(body["id"], "validate"), {"approve": True}, format="json"
    )
    assert validated.json()["status"] == "VALIDADO"

    warehouse = as_role(Role.WAREHOUSE)
    reserved = warehouse.post(req_url(body["id"], "reserve"))
    assert reserved.json()["status"] == "RESERVADO"
    assert stock(setup) == 10  # reservar não mexe no stock

    delivered = warehouse.post(req_url(body["id"], "deliver"))
    assert delivered.status_code == 200, delivered.json()
    assert delivered.json()["status"] == "ENTREGUE"
    assert delivered.json()["delivered_by"]
    assert stock(setup) == 8
    detail = as_role(Role.ADMIN).get(url("order", order["id"])).json()
    line = next(i for i in detail["items"] if i["id"] == order["line"]["id"])
    assert line["issued_quantity"] == "2.00"
    assert StockMovement.objects.filter(reference_id=order["line"]["id"]).count() == 1
    assert AuditLog.objects.filter(action="part_request.delivered").exists()


def test_chief_request_is_born_validated(as_role, order):
    response = ask(as_role(Role.WORKSHOP_CHIEF), order)

    assert response.json()["status"] == "VALIDADO"
    assert response.json()["validated_by"]


def test_cannot_request_more_than_approved(as_role, order):
    mechanic = as_role(Role.MECHANIC)
    assert ask(mechanic, order, "2").status_code == 201

    response = ask(mechanic, order, "2")  # 3 aprovadas, 2 já pedidas

    assert response.status_code == 409
    assert code(response) == "PART_QUANTITY_EXCEEDED"
    assert response.json()["error"]["details"]["remaining"] == "1.00"


def test_rejection_needs_a_reason_and_frees_the_quantity(as_role, order):
    mechanic = as_role(Role.MECHANIC)
    chief = as_role(Role.WORKSHOP_CHIEF)
    first = ask(mechanic, order, "3").json()

    no_reason = chief.post(req_url(first["id"], "validate"), {"approve": False}, format="json")
    rejected = chief.post(
        req_url(first["id"], "validate"),
        {"approve": False, "note": "Já há na bancada"},
        format="json",
    )

    assert no_reason.status_code == 400
    assert rejected.json()["status"] == "REJEITADO"
    assert rejected.json()["status_note"] == "Já há na bancada"
    assert ask(mechanic, order, "3").status_code == 201


def test_without_free_stock_the_request_waits_for_purchase(as_role, setup, order):  # noqa: F811
    chief = as_role(Role.WORKSHOP_CHIEF)
    warehouse = as_role(Role.WAREHOUSE)
    # Outra OS reserva 9 das 10 unidades.
    other, other_line = approved_order(as_role(Role.ADMIN), setup, quantity="9")
    big = chief.post(
        REQUESTS,
        {"service_order": other["id"], "item": other_line["id"], "quantity": "9"},
        format="json",
    ).json()
    assert warehouse.post(req_url(big["id"], "reserve")).json()["status"] == "RESERVADO"

    mine = ask(chief, order, "2").json()
    response = warehouse.post(req_url(mine["id"], "reserve"))

    assert response.json()["status"] == "SEM_STOCK"
    assert "livre 1" in response.json()["status_note"]

    # Libertada a outra reserva, nova tentativa reserva.
    warehouse.post(req_url(big["id"], "cancel"), {"reason": "Cliente desistiu"}, format="json")
    assert warehouse.post(req_url(mine["id"], "reserve")).json()["status"] == "RESERVADO"


def test_direct_issue_cannot_consume_stock_reserved_for_another_order(as_role, setup, order):  # noqa: F811
    chief = as_role(Role.WORKSHOP_CHIEF)
    admin = as_role(Role.ADMIN)
    other, other_line = approved_order(admin, setup, quantity="9")
    big = chief.post(
        REQUESTS,
        {"service_order": other["id"], "item": other_line["id"], "quantity": "9"},
        format="json",
    ).json()
    as_role(Role.WAREHOUSE).post(req_url(big["id"], "reserve"))

    response = admin.post(
        url("order", order["id"], "issue-parts"),
        {"lines": [{"item": order["line"]["id"], "quantity": "2"}]},
        format="json",
    )

    assert response.status_code == 409
    assert code(response) == "STOCK_RESERVED"
    assert stock(setup) == 10


def test_mechanic_cannot_validate_or_move_stock(as_role, order):
    mechanic = as_role(Role.MECHANIC)
    created = ask(mechanic, order).json()

    assert mechanic.post(req_url(created["id"], "validate"), {"approve": True}).status_code == 403
    assert mechanic.post(req_url(created["id"], "reserve")).status_code == 403
    assert mechanic.post(req_url(created["id"], "deliver")).status_code == 403


@pytest.mark.parametrize("role", [Role.RECEPTIONIST, Role.WAREHOUSE, Role.CASHIER])
def test_only_technical_roles_request_parts(as_role, order, role):
    assert ask(as_role(role), order).status_code == 403


def test_requester_cancels_but_others_cannot(as_role, order):
    created = ask(as_role(Role.MECHANIC), order).json()

    cashier = as_role(Role.CASHIER).post(req_url(created["id"], "cancel"), format="json")
    own = as_role(Role.MECHANIC).post(req_url(created["id"], "cancel"), format="json")

    assert cashier.status_code == 403
    assert own.json()["status"] == "CANCELADO"


def test_warehouse_queue_filters_by_status(as_role, order):
    ask(as_role(Role.MECHANIC), order, "1")
    ask(as_role(Role.WORKSHOP_CHIEF), order, "1")

    queue = as_role(Role.WAREHOUSE).get(REQUESTS, {"status": "VALIDADO,SEM_STOCK"}).json()

    assert [r["status"] for r in queue["results"]] == ["VALIDADO"]


def test_cancelling_the_order_cancels_open_requests(as_role, order):
    created = ask(as_role(Role.WORKSHOP_CHIEF), order).json()
    as_role(Role.WAREHOUSE).post(req_url(created["id"], "reserve"))

    response = as_role(Role.MANAGER).post(
        url("order", order["id"], "transition"),
        {"to": "CANCELADA", "reason": "Cliente levou a viatura"},
        format="json",
    )

    assert response.status_code == 200, response.json()
    assert PartRequest.objects.get(pk=created["id"]).status == "CANCELADO"
