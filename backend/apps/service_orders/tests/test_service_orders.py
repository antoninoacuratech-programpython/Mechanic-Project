"""Orçamentos, OS e tarefas — fluxo completo e regras."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.core.money import line_amounts
from apps.core.services import next_document_number
from apps.customers.tests.factories import CustomerFactory
from apps.diagnostics.tests.factories import DiagnosticFactory
from apps.service_orders.models import (
    OrderStatus,
    QuoteStatus,
    ServiceOrder,
    ServiceOrderTask,
    TaskStatus,
)
from apps.vehicles.models import MileageReading
from apps.vehicles.tests.factories import VehicleFactory

from .factories import CatalogItemFactory, QuoteFactory, ServiceOrderFactory, TaskFactory

pytestmark = pytest.mark.django_db

QUOTES = reverse("service_orders:quote-list")
ORDERS = reverse("service_orders:order-list")
TASKS = reverse("service_orders:task-list")


def code(response):
    return response.json()["error"]["code"]


def url(kind, obj, name="detail"):
    return reverse(
        f"service_orders:{kind}-{name}", kwargs={"pk": obj if isinstance(obj, str) else obj.pk}
    )


@pytest.fixture(autouse=True)
def configured(oficina):
    """IVA a 14 % e orçamentos válidos por 15 dias."""
    oficina.quote_validity_days = 15
    oficina.save()
    return oficina


@pytest.fixture
def setup(mechanic_user):
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer, current_mileage=50_000)
    mechanic = mechanic_user.mechanic_profile
    return {"customer": customer, "vehicle": vehicle, "mechanic": mechanic}


def parties(setup):
    return {
        "customer": str(setup["customer"].pk),
        "vehicle": str(setup["vehicle"].pk),
    }


LINES = [
    {
        "item_type": "LABOUR",
        "description": "Substituir pastilhas",
        "quantity": "1",
        "unit_price": "15000.00",
    },
    {
        "item_type": "PART",
        "description": "Pastilhas dianteiras",
        "quantity": "2",
        "unit_price": "8500.50",
        "discount": "1000.00",
    },
]


# --- Dinheiro e numeração -----------------------------------------------------------


def test_line_amounts_round_half_up_per_line():
    base, tax, total = line_amounts(Decimal("3"), Decimal("33.335"), Decimal("0"), Decimal("14"))
    assert (base, tax, total) == (Decimal("100.01"), Decimal("14.00"), Decimal("114.01"))
    assert line_amounts(Decimal(1), Decimal(5), Decimal(10), Decimal(14))[0] == Decimal("0.00")


def test_document_numbers_are_sequential_per_type():
    year = timezone.localdate().year
    with transaction.atomic():
        first = next_document_number(doc_type="OS", prefix="OS")
        second = next_document_number(doc_type="OS", prefix="OS")
        quote = next_document_number(doc_type="ORC", prefix="ORC")
    assert (first, second) == (f"OS-{year}-000001", f"OS-{year}-000002")
    assert quote == f"ORC-{year}-000001"


# --- Orçamentos ---------------------------------------------------------------------


def test_create_quote_computes_totals_in_backend(as_role, setup):
    response = as_role(Role.RECEPTIONIST).post(QUOTES, {**parties(setup), "items": LINES})

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["number"].startswith(f"ORC-{timezone.localdate().year}-")
    assert body["status"] == "RASCUNHO"
    # 15000 + (2 × 8500,50 − 1000) = 31001,00; IVA 14 % = 4340,14
    assert body["subtotal"] == "31001.00"
    assert body["tax_total"] == "4340.14"
    assert body["total"] == "35341.14"
    assert body["items"][1]["tax_rate"] == "14.00"


def test_catalog_fills_description_and_price(as_role, setup):
    item = CatalogItemFactory(name="Mudança de óleo", default_price=12500)

    response = as_role(Role.ADMIN).post(
        QUOTES, {**parties(setup), "items": [{"item_type": "LABOUR", "service_item": str(item.pk)}]}
    )

    line = response.json()["items"][0]
    assert line["description"] == "Mudança de óleo"
    assert line["unit_price"] == "12500.00"


def test_quote_requires_vat_configured(as_role, configured, setup):
    configured.default_vat_rate = None
    configured.save()

    response = as_role(Role.ADMIN).post(QUOTES, {**parties(setup), "items": LINES})

    assert response.status_code == 409 and code(response) == "VAT_RATE_NOT_CONFIGURED"


def test_editing_sent_quote_creates_revision(as_role, setup):
    client = as_role(Role.RECEPTIONIST)
    quote = client.post(QUOTES, {**parties(setup), "items": LINES}).json()
    client.post(url("quote", quote["id"], "send"))

    edited = client.patch(url("quote", quote["id"]), {"items": LINES[:1]})

    assert edited.json()["status"] == "RASCUNHO"
    assert edited.json()["revision"] == 2
    assert edited.json()["total"] == "17100.00"


def test_decision_requires_sent_quote_and_reason_to_reject(as_role, setup):
    client = as_role(Role.RECEPTIONIST)
    quote = client.post(QUOTES, {**parties(setup), "items": LINES}).json()
    decide = url("quote", quote["id"], "decide")

    early = client.post(
        decide, {"approve": True, "channel": "TELEFONE", "decided_by_name": "Cliente"}
    )
    client.post(url("quote", quote["id"], "send"))
    no_reason = client.post(decide, {"approve": False, "channel": "TELEFONE"})
    approved = client.post(
        decide, {"approve": True, "channel": "PRESENCIAL", "decided_by_name": "João Domingos"}
    )
    locked = client.patch(url("quote", quote["id"]), {"notes": "x"})

    assert early.status_code == 409
    assert no_reason.status_code == 400
    assert approved.json()["status"] == "APROVADO"
    assert approved.json()["decided_by_name"] == "João Domingos"
    assert approved.json()["decision_channel_label"] == "Presencial"
    assert locked.status_code == 409 and code(locked) == "QUOTE_LOCKED"


def test_expired_quote_cannot_be_approved(as_role, setup):
    quote = QuoteFactory(
        customer=setup["customer"],
        vehicle=setup["vehicle"],
        status=QuoteStatus.ENVIADO,
        valid_until=timezone.localdate() - timedelta(days=1),
    )

    response = as_role(Role.ADMIN).post(
        url("quote", quote, "decide"),
        {"approve": True, "channel": "TELEFONE", "decided_by_name": "Cliente"},
    )

    assert response.status_code == 409 and code(response) == "QUOTE_EXPIRED"
    quote.refresh_from_db()
    assert quote.status == QuoteStatus.EXPIRADO


def test_mechanic_cannot_record_customer_decision(as_role, setup):
    order = TaskFactory(mechanic=setup["mechanic"]).service_order
    quote = QuoteFactory(
        status=QuoteStatus.ENVIADO,
        service_order=order,
        customer=order.customer,
        vehicle=order.vehicle,
    )

    response = as_role(Role.MECHANIC).post(
        url("quote", quote, "decide"),
        {"approve": True, "channel": "TELEFONE", "decided_by_name": "Cliente"},
    )

    assert response.status_code == 403


# --- Fluxo completo da OS -------------------------------------------------------------


def test_full_order_lifecycle(as_role, setup):
    reception = as_role(Role.RECEPTIONIST)
    admin = as_role(Role.ADMIN)
    mechanic = as_role(Role.MECHANIC)

    # Abertura com quilometragem de entrada
    order = reception.post(ORDERS, {**parties(setup), "mileage_in": 51_000}).json()
    assert order["number"].startswith(f"OS-{timezone.localdate().year}-")
    assert order["status"] == "ABERTA"
    assert MileageReading.objects.filter(source="ORDER_IN", value=51_000).exists()

    # Orçamento para a OS → enviado → OS aguarda aprovação
    quote = reception.post(QUOTES, {"service_order": order["id"], "items": LINES}).json()
    reception.post(url("quote", quote["id"], "send"))
    assert ServiceOrder.objects.get(pk=order["id"]).status == OrderStatus.AGUARDANDO_APROVACAO

    # Aprovação → linhas copiadas (snapshot) e OS aprovada
    reception.post(
        url("quote", quote["id"], "decide"),
        {"approve": True, "channel": "TELEFONE", "decided_by_name": "Cliente"},
    )
    detail = reception.get(url("order", order["id"])).json()
    assert detail["status"] == "APROVADA"
    assert detail["total"] == "35341.14"
    assert len(detail["items"]) == 2

    # Execução exige tarefas
    refused = admin.post(url("order", order["id"], "transition"), {"to": "EM_EXECUCAO"})
    assert code(refused) == "ORDER_NO_TASKS"
    task = admin.post(
        TASKS,
        {
            "service_order": order["id"],
            "mechanic": str(setup["mechanic"].pk),
            "title": "Substituir pastilhas",
        },
    ).json()
    admin.post(url("order", order["id"], "transition"), {"to": "EM_EXECUCAO"})

    # O mecânico trabalha na sua tarefa
    assert mechanic.post(url("task", task["id"], "start")).json()["status"] == "EM_CURSO"
    assert mechanic.post(url("task", task["id"], "complete")).json()["status"] == "CONCLUIDA"

    # Controlo de qualidade, conclusão com km de saída, entrega
    admin.post(url("order", order["id"], "transition"), {"to": "CONTROLO_QUALIDADE"})
    manual = admin.post(
        url("order", order["id"], "transition"), {"to": "CONCLUIDA", "mileage_out": 51_012}
    )
    assert code(manual) == "INVALID_TRANSITION"  # só pela inspecção registada
    checklist = admin.get(reverse("service_orders:order-quality-checklist")).json()
    items = [{"label": label, "ok": True} for label in checklist]
    check = url("order", order["id"], "quality-check")
    no_km = admin.post(check, {"approve": True, "items": items}, format="json")
    assert no_km.status_code == 400
    done = admin.post(
        check, {"approve": True, "items": items, "mileage_out": 51_012}, format="json"
    )
    assert done.json()["status"] == "CONCLUIDA"
    deliver = url("order", order["id"], "transition")
    assert code(reception.post(deliver, {"to": "ENTREGUE"})) == "DELIVERY_NOT_INVOICED"
    cashier = as_role(Role.CASHIER)
    invoice = cashier.post(
        reverse("billing:invoice-list"), {"service_order": order["id"]}, format="json"
    ).json()
    cashier.post(
        reverse("billing:invoice-pay", kwargs={"pk": invoice["id"]}),
        {"amount": invoice["total"], "method": "NUMERARIO"},
        format="json",
    )
    delivered = reception.post(deliver, {"to": "ENTREGUE"})
    assert delivered.json()["status"] == "ENTREGUE"
    history = [h["to_status"] for h in delivered.json()["history"]]
    assert history == [
        "ABERTA",
        "AGUARDANDO_APROVACAO",
        "APROVADA",
        "EM_EXECUCAO",
        "CONTROLO_QUALIDADE",
        "CONCLUIDA",
        "ENTREGUE",
    ]


def test_approved_prices_are_frozen(as_role, setup):
    """Mudar o catálogo depois da aprovação não altera a OS."""
    item = CatalogItemFactory(default_price=10_000)
    client = as_role(Role.ADMIN)
    order = client.post(ORDERS, {**parties(setup), "mileage_in": 51_000}).json()
    quote = client.post(
        QUOTES,
        {
            "service_order": order["id"],
            "items": [{"item_type": "LABOUR", "service_item": str(item.pk)}],
        },
    ).json()
    client.post(url("quote", quote["id"], "send"))
    client.post(
        url("quote", quote["id"], "decide"),
        {"approve": True, "channel": "TELEFONE", "decided_by_name": "Cliente"},
    )

    item.default_price = 99_999
    item.save()

    assert client.get(url("order", order["id"])).json()["items"][0]["unit_price"] == "10000.00"


def test_additional_work_needs_new_approval(as_role, setup):
    """Trabalho adicional durante a execução: nova aprovação; rejeitado, a OS volta a aprovada."""
    order = ServiceOrderFactory(
        customer=setup["customer"],
        vehicle=setup["vehicle"],
        status=OrderStatus.EM_EXECUCAO,
    )
    client = as_role(Role.ADMIN)
    first = client.post(QUOTES, {"service_order": str(order.pk), "items": LINES}).json()
    duplicate = client.post(QUOTES, {"service_order": str(order.pk), "items": LINES})
    client.post(url("quote", first["id"], "send"))
    order.refresh_from_db()
    assert order.status == OrderStatus.AGUARDANDO_APROVACAO
    assert code(duplicate) == "QUOTE_PENDING_FOR_ORDER"

    # Já havia trabalho aprovado: a rejeição devolve a OS a "Aprovada".
    order.items.create(
        item_type="LABOUR",
        description="Inicial",
        quantity=1,
        unit_price=1000,
        tax_rate=14,
        line_subtotal=1000,
        line_tax=140,
        line_total=1140,
    )
    client.post(
        url("quote", first["id"], "decide"),
        {
            "approve": False,
            "channel": "TELEFONE",
            "reason": "Fica para depois",
            "decided_by_name": "Cliente",
        },
    )
    order.refresh_from_db()
    assert order.status == OrderStatus.APROVADA


def test_quote_from_diagnostic_then_order(as_role, setup):
    diagnostic = DiagnosticFactory(
        customer=setup["customer"],
        vehicle=setup["vehicle"],
        mileage_in=52_000,
    )
    client = as_role(Role.ADMIN)
    quote = client.post(QUOTES, {"diagnostic": str(diagnostic.pk), "items": LINES}).json()
    client.post(url("quote", quote["id"], "send"))
    client.post(
        url("quote", quote["id"], "decide"),
        {"approve": True, "channel": "PRESENCIAL", "decided_by_name": "Cliente"},
    )

    order = client.post(url("quote", quote["id"], "create-order"), {})
    again = client.post(url("quote", quote["id"], "create-order"), {})

    assert order.status_code == 201, order.json()
    assert order.json()["status"] == "APROVADA"
    assert order.json()["mileage_in"] == 52_000
    assert order.json()["diagnostic"] == str(diagnostic.pk)
    assert len(order.json()["items"]) == 2
    assert code(again) == "QUOTE_ALREADY_HAS_ORDER"


def test_cancel_requires_reason_and_permission(as_role, setup):
    # O mecânico tem uma tarefa na OS (vê-a), mas não pode cancelar.
    order = TaskFactory(mechanic=setup["mechanic"]).service_order

    by_mechanic = as_role(Role.MECHANIC).post(
        url("order", order, "transition"), {"to": "CANCELADA", "reason": "Desistiu"}
    )
    by_reception = as_role(Role.RECEPTIONIST).post(
        url("order", order, "transition"), {"to": "CANCELADA", "reason": "Desistiu"}
    )
    manager = as_role(Role.MANAGER)
    no_reason = manager.post(url("order", order, "transition"), {"to": "CANCELADA"})
    ok = manager.post(url("order", order, "transition"), {"to": "CANCELADA", "reason": "Desistiu"})

    assert by_mechanic.status_code == 403
    assert by_reception.status_code == 403
    assert no_reason.status_code == 400
    assert ok.json()["status"] == "CANCELADA"


def test_approval_is_not_a_manual_transition(as_role):
    order = ServiceOrderFactory(status=OrderStatus.AGUARDANDO_APROVACAO)

    response = as_role(Role.ADMIN).post(url("order", order, "transition"), {"to": "APROVADA"})

    assert response.status_code == 409 and code(response) == "INVALID_TRANSITION"


def test_reopen_only_admin_with_reason(as_role):
    order = ServiceOrderFactory(status=OrderStatus.ENTREGUE)

    reception = as_role(Role.RECEPTIONIST).post(url("order", order, "reopen"), {"reason": "x"})
    admin = as_role(Role.ADMIN)
    no_reason = admin.post(url("order", order, "reopen"), {"reason": ""})
    ok = admin.post(url("order", order, "reopen"), {"reason": "Ruído voltou"})

    assert reception.status_code == 403
    assert no_reason.status_code == 400
    assert ok.json()["status"] == "EM_EXECUCAO"


# --- Tarefas ------------------------------------------------------------------------


def test_task_time_tracking_and_single_running_task(as_role):
    order = ServiceOrderFactory(status=OrderStatus.EM_EXECUCAO)
    first = TaskFactory(service_order=order)
    second = TaskFactory(service_order=order, mechanic=first.mechanic)
    admin = as_role(Role.ADMIN)

    admin.post(url("task", first, "start"))
    blocked = admin.post(url("task", second, "start"))
    ServiceOrderTask.objects.filter(pk=first.pk).update(
        running_since=timezone.now() - timedelta(minutes=90)
    )
    paused = admin.post(url("task", first, "pause"))

    assert code(blocked) == "TASK_ALREADY_RUNNING"
    assert paused.json()["status"] == "PAUSADA"
    assert paused.json()["worked_hours"] == "1.50"


def test_mechanic_works_only_on_own_tasks(as_role, setup):
    order = ServiceOrderFactory(status=OrderStatus.EM_EXECUCAO)
    mine = TaskFactory(service_order=order, mechanic=setup["mechanic"])
    other = TaskFactory(service_order=order)
    mechanic = as_role(Role.MECHANIC)

    listed = {t["id"] for t in mechanic.get(TASKS).json()["results"]}
    started = mechanic.post(url("task", mine, "start"))
    foreign = mechanic.post(url("task", other, "start"))
    assign = mechanic.post(
        TASKS, {"service_order": str(order.pk), "mechanic": str(mine.mechanic_id), "title": "x"}
    )

    assert listed == {str(mine.pk)}
    assert started.status_code == 200
    assert foreign.status_code == 404
    assert assign.status_code == 403


def test_task_needs_order_in_progress_to_start(as_role):
    task = TaskFactory(service_order__status=OrderStatus.APROVADA)

    response = as_role(Role.ADMIN).post(url("task", task, "start"))

    assert code(response) == "ORDER_NOT_IN_PROGRESS"
    task.refresh_from_db()
    assert task.status == TaskStatus.PENDENTE


def test_mechanic_sees_only_his_orders_and_no_quotes(as_role, setup):
    mine = TaskFactory(mechanic=setup["mechanic"]).service_order
    QuoteFactory(service_order=mine, customer=mine.customer, vehicle=mine.vehicle)
    ServiceOrderFactory()
    mechanic = as_role(Role.MECHANIC)

    orders = {o["id"] for o in mechanic.get(ORDERS).json()["results"]}

    assert orders == {str(mine.pk)}
    assert mechanic.get(QUOTES).status_code == 403
