"""Orçamentos, OS e tarefas (Tarefa 3.6) — fluxo completo e regras."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services as account_services
from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.core.money import line_amounts
from apps.customers.tests.factories import CustomerFactory
from apps.diagnostics.tests.factories import DiagnosticFactory
from apps.mechanics.tests.factories import MechanicFactory
from apps.service_orders.models import (
    OrderStatus,
    Quote,
    QuoteStatus,
    ServiceOrder,
    ServiceOrderTask,
    TaskStatus,
)
from apps.subscriptions.services import get_subscription
from apps.tenants.tests.factories import TenantFactory
from apps.vehicles.models import MileageReading
from apps.vehicles.tests.factories import VehicleFactory
from apps.workshops.services import next_document_number
from apps.workshops.tests.factories import WorkshopFactory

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


@pytest.fixture
def company():
    tenant = TenantFactory()
    tenant.settings.default_vat_rate = Decimal("14.00")
    tenant.settings.quote_validity_days = 15
    tenant.settings.save()
    return tenant


@pytest.fixture
def setup(company):
    workshop = WorkshopFactory(tenant=company, code="TAL")
    customer = CustomerFactory(tenant=company)
    vehicle = VehicleFactory(tenant=company, customer=customer, current_mileage=50_000)
    mechanic = MechanicFactory(tenant=company, workshop=workshop)
    return {"workshop": workshop, "customer": customer, "vehicle": vehicle, "mechanic": mechanic}


@pytest.fixture
def as_role(company, client_for):
    def make(role, user=None):
        membership = account_services.add_membership(
            tenant=company, user=user or UserFactory(), role=role, all_workshops=True
        )
        return client_for(membership.user, membership)

    return make


def parties(setup):
    return {
        "workshop": str(setup["workshop"].pk),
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


def test_document_numbers_are_sequential_per_workshop_and_type(company):
    workshop = WorkshopFactory(tenant=company, code="LDA")
    year = timezone.localdate().year
    with transaction.atomic():
        first = next_document_number(workshop=workshop, doc_type="OS")
        second = next_document_number(workshop=workshop, doc_type="OS")
        quote = next_document_number(workshop=workshop, doc_type="ORC", prefix="ORC-")
    assert (first, second) == (f"LDA-{year}-000001", f"LDA-{year}-000002")
    assert quote == f"ORC-LDA-{year}-000001"


# --- Orçamentos ---------------------------------------------------------------------


def test_create_quote_computes_totals_in_backend(as_role, setup):
    response = as_role(Role.RECEPTIONIST).post(QUOTES, {**parties(setup), "items": LINES})

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["number"].startswith("ORC-TAL-")
    assert body["status"] == "RASCUNHO"
    # 15000 + (2 × 8500,50 − 1000) = 31001,00; IVA 14 % = 4340,14
    assert body["subtotal"] == "31001.00"
    assert body["tax_total"] == "4340.14"
    assert body["total"] == "35341.14"
    assert body["items"][1]["tax_rate"] == "14.00"


def test_catalog_fills_description_and_price(as_role, company, setup):
    item = CatalogItemFactory(tenant=company, name="Mudança de óleo", default_price=12500)

    response = as_role(Role.OWNER).post(
        QUOTES, {**parties(setup), "items": [{"item_type": "LABOUR", "service_item": str(item.pk)}]}
    )

    line = response.json()["items"][0]
    assert line["description"] == "Mudança de óleo"
    assert line["unit_price"] == "12500.00"


def test_quote_requires_vat_configured(as_role, company, setup):
    company.settings.default_vat_rate = None
    company.settings.save()

    response = as_role(Role.OWNER).post(QUOTES, {**parties(setup), "items": LINES})

    assert response.status_code == 409 and code(response) == "VAT_RATE_NOT_CONFIGURED"


def test_editing_sent_quote_creates_revision(as_role, setup):
    client = as_role(Role.RECEPTIONIST)
    quote = client.post(QUOTES, {**parties(setup), "items": LINES}).json()
    client.post(url("quote", quote["id"], "send"))

    edited = client.patch(url("quote", quote["id"]), {"items": LINES[:1]})

    assert edited.json()["status"] == "RASCUNHO"
    assert edited.json()["revision"] == 2
    assert edited.json()["total"] == "17100.00"


def test_decision_requires_sent_quote_and_reason_to_reject(as_role, company, setup):
    client = as_role(Role.RECEPTIONIST)
    quote = client.post(QUOTES, {**parties(setup), "items": LINES}).json()
    decide = url("quote", quote["id"], "decide")

    early = client.post(decide, {"approve": True, "channel": "TELEFONE"})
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


def test_expired_quote_cannot_be_approved(as_role, company, setup):
    quote = QuoteFactory(
        tenant=company,
        workshop=setup["workshop"],
        customer=setup["customer"],
        vehicle=setup["vehicle"],
        status=QuoteStatus.ENVIADO,
        valid_until=timezone.localdate() - timedelta(days=1),
    )

    response = as_role(Role.OWNER).post(
        url("quote", quote, "decide"), {"approve": True, "channel": "TELEFONE"}
    )

    assert response.status_code == 409 and code(response) == "QUOTE_EXPIRED"
    quote.refresh_from_db()
    assert quote.status == QuoteStatus.EXPIRADO


def test_chief_cannot_record_customer_decision(as_role, company, setup):
    quote = QuoteFactory(tenant=company, status=QuoteStatus.ENVIADO)

    response = as_role(Role.WORKSHOP_CHIEF).post(
        url("quote", quote, "decide"), {"approve": True, "channel": "TELEFONE"}
    )

    assert response.status_code == 403


# --- Fluxo completo da OS -------------------------------------------------------------


def test_full_order_lifecycle(as_role, company, setup):
    reception = as_role(Role.RECEPTIONIST)
    chief = as_role(Role.WORKSHOP_CHIEF)
    mechanic_user = UserFactory()
    setup["mechanic"].user = mechanic_user
    setup["mechanic"].save()
    mechanic = as_role(Role.MECHANIC, user=mechanic_user)

    # Abertura com quilometragem de entrada
    order = reception.post(ORDERS, {**parties(setup), "mileage_in": 51_000}).json()
    assert order["number"].startswith("TAL-")
    assert order["status"] == "ABERTA"
    assert MileageReading.objects.filter(source="ORDER_IN", value=51_000).exists()

    # Orçamento para a OS → enviado → OS aguarda aprovação
    quote = reception.post(QUOTES, {"service_order": order["id"], "items": LINES}).json()
    reception.post(url("quote", quote["id"], "send"))
    assert ServiceOrder.objects.get(pk=order["id"]).status == OrderStatus.AGUARDANDO_APROVACAO

    # Aprovação → linhas copiadas (snapshot) e OS aprovada
    reception.post(url("quote", quote["id"], "decide"), {"approve": True, "channel": "TELEFONE"})
    detail = reception.get(url("order", order["id"])).json()
    assert detail["status"] == "APROVADA"
    assert detail["total"] == "35341.14"
    assert len(detail["items"]) == 2

    # Execução exige tarefas
    refused = chief.post(url("order", order["id"], "transition"), {"to": "EM_EXECUCAO"})
    assert code(refused) == "ORDER_NO_TASKS"
    task = chief.post(
        TASKS,
        {
            "service_order": order["id"],
            "mechanic": str(setup["mechanic"].pk),
            "title": "Substituir pastilhas",
        },
    ).json()
    chief.post(url("order", order["id"], "transition"), {"to": "EM_EXECUCAO"})

    # O mecânico trabalha na sua tarefa
    assert mechanic.post(url("task", task["id"], "start")).json()["status"] == "EM_CURSO"
    assert mechanic.post(url("task", task["id"], "complete")).json()["status"] == "CONCLUIDA"

    # Controlo de qualidade, conclusão com km de saída, entrega
    chief.post(url("order", order["id"], "transition"), {"to": "CONTROLO_QUALIDADE"})
    no_km = chief.post(url("order", order["id"], "transition"), {"to": "CONCLUIDA"})
    assert no_km.status_code == 400
    done = chief.post(
        url("order", order["id"], "transition"), {"to": "CONCLUIDA", "mileage_out": 51_012}
    )
    assert done.json()["status"] == "CONCLUIDA"
    delivered = reception.post(url("order", order["id"], "transition"), {"to": "ENTREGUE"})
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


def test_approved_prices_are_frozen(as_role, company, setup):
    """Mudar o catálogo depois da aprovação não altera a OS (RF-SOR-13)."""
    item = CatalogItemFactory(tenant=company, default_price=10_000)
    client = as_role(Role.OWNER)
    order = client.post(ORDERS, {**parties(setup), "mileage_in": 51_000}).json()
    quote = client.post(
        QUOTES,
        {
            "service_order": order["id"],
            "items": [{"item_type": "LABOUR", "service_item": str(item.pk)}],
        },
    ).json()
    client.post(url("quote", quote["id"], "send"))
    client.post(url("quote", quote["id"], "decide"), {"approve": True, "channel": "TELEFONE"})

    item.default_price = 99_999
    item.save()

    assert client.get(url("order", order["id"])).json()["items"][0]["unit_price"] == "10000.00"


def test_additional_work_needs_new_approval(as_role, company, setup):
    """Trabalho adicional durante a execução: nova aprovação; rejeitado, a OS volta a aprovada."""
    order = ServiceOrderFactory(
        tenant=company,
        workshop=setup["workshop"],
        customer=setup["customer"],
        vehicle=setup["vehicle"],
        status=OrderStatus.EM_EXECUCAO,
    )
    client = as_role(Role.OWNER)
    first = client.post(QUOTES, {"service_order": str(order.pk), "items": LINES}).json()
    duplicate = client.post(QUOTES, {"service_order": str(order.pk), "items": LINES})
    client.post(url("quote", first["id"], "send"))
    order.refresh_from_db()
    assert order.status == OrderStatus.AGUARDANDO_APROVACAO
    assert code(duplicate) == "QUOTE_PENDING_FOR_ORDER"

    # Já havia trabalho aprovado: a rejeição devolve a OS a "Aprovada".
    order.items.create(
        tenant=company,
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
        {"approve": False, "channel": "TELEFONE", "reason": "Fica para depois"},
    )
    order.refresh_from_db()
    assert order.status == OrderStatus.APROVADA


def test_quote_from_diagnostic_then_order(as_role, company, setup):
    diagnostic = DiagnosticFactory(
        tenant=company,
        workshop=setup["workshop"],
        customer=setup["customer"],
        vehicle=setup["vehicle"],
        mileage_in=52_000,
    )
    client = as_role(Role.OWNER)
    quote = client.post(QUOTES, {"diagnostic": str(diagnostic.pk), "items": LINES}).json()
    client.post(url("quote", quote["id"], "send"))
    client.post(url("quote", quote["id"], "decide"), {"approve": True, "channel": "PRESENCIAL"})

    order = client.post(url("quote", quote["id"], "create-order"), {})
    again = client.post(url("quote", quote["id"], "create-order"), {})

    assert order.status_code == 201, order.json()
    assert order.json()["status"] == "APROVADA"
    assert order.json()["mileage_in"] == 52_000
    assert order.json()["diagnostic"] == str(diagnostic.pk)
    assert len(order.json()["items"]) == 2
    assert code(again) == "QUOTE_ALREADY_HAS_ORDER"


def test_cancel_requires_reason_and_permission(as_role, company):
    order = ServiceOrderFactory(tenant=company)

    by_reception = as_role(Role.RECEPTIONIST).post(
        url("order", order, "transition"), {"to": "CANCELADA", "reason": "Desistiu"}
    )
    no_reason = as_role(Role.MANAGER).post(url("order", order, "transition"), {"to": "CANCELADA"})
    ok = as_role(Role.MANAGER).post(
        url("order", order, "transition"), {"to": "CANCELADA", "reason": "Desistiu"}
    )

    assert by_reception.status_code == 403
    assert no_reason.status_code == 400
    assert ok.json()["status"] == "CANCELADA"


def test_approval_is_not_a_manual_transition(as_role, company):
    order = ServiceOrderFactory(tenant=company, status=OrderStatus.AGUARDANDO_APROVACAO)

    response = as_role(Role.OWNER).post(url("order", order, "transition"), {"to": "APROVADA"})

    assert response.status_code == 409 and code(response) == "INVALID_TRANSITION"


def test_reopen_only_management_with_reason(as_role, company):
    order = ServiceOrderFactory(tenant=company, status=OrderStatus.ENTREGUE)

    chief = as_role(Role.WORKSHOP_CHIEF).post(url("order", order, "reopen"), {"reason": "x"})
    manager = as_role(Role.MANAGER).post(url("order", order, "reopen"), {"reason": "Ruído voltou"})

    assert chief.status_code == 403
    assert manager.json()["status"] == "EM_EXECUCAO"


def test_monthly_order_limit(as_role, company, setup):
    plan = get_subscription(company).plan
    plan.max_orders_month = 0
    plan.save()

    response = as_role(Role.OWNER).post(ORDERS, {**parties(setup), "mileage_in": 51_000})

    assert response.status_code == 403 and code(response) == "PLAN_LIMIT_REACHED"


# --- Tarefas ------------------------------------------------------------------------


def test_task_time_tracking_and_single_running_task(as_role, company):
    order = ServiceOrderFactory(tenant=company, status=OrderStatus.EM_EXECUCAO)
    first = TaskFactory(tenant=company, service_order=order)
    second = TaskFactory(tenant=company, service_order=order, mechanic=first.mechanic)
    chief = as_role(Role.WORKSHOP_CHIEF)

    chief.post(url("task", first, "start"))
    blocked = chief.post(url("task", second, "start"))
    ServiceOrderTask.objects.filter(pk=first.pk).update(
        running_since=timezone.now() - timedelta(minutes=90)
    )
    paused = chief.post(url("task", first, "pause"))

    assert code(blocked) == "TASK_ALREADY_RUNNING"
    assert paused.json()["status"] == "PAUSADA"
    assert paused.json()["worked_hours"] == "1.50"


def test_mechanic_works_only_on_own_tasks(as_role, company):
    order = ServiceOrderFactory(tenant=company, status=OrderStatus.EM_EXECUCAO)
    user = UserFactory()
    mine = TaskFactory(tenant=company, service_order=order, mechanic__user=user)
    other = TaskFactory(tenant=company, service_order=order)
    mechanic = as_role(Role.MECHANIC, user=user)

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


def test_task_needs_order_in_progress_to_start(as_role, company):
    task = TaskFactory(tenant=company, service_order__status=OrderStatus.APROVADA)

    response = as_role(Role.OWNER).post(url("task", task, "start"))

    assert code(response) == "ORDER_NOT_IN_PROGRESS"
    task.refresh_from_db()
    assert task.status == TaskStatus.PENDENTE


def test_quotes_and_orders_hidden_from_mechanic_unless_involved(as_role, company):
    user = UserFactory()
    mine = TaskFactory(tenant=company, mechanic__user=user).service_order
    QuoteFactory(
        tenant=company,
        service_order=mine,
        workshop=mine.workshop,
        customer=mine.customer,
        vehicle=mine.vehicle,
    )
    ServiceOrderFactory(tenant=company)
    QuoteFactory(tenant=company)
    mechanic = as_role(Role.MECHANIC, user=user)

    orders = {o["id"] for o in mechanic.get(ORDERS).json()["results"]}
    quotes = mechanic.get(QUOTES).json()["results"]

    assert orders == {str(mine.pk)}
    assert len(quotes) == 1 and Quote.objects.get(pk=quotes[0]["id"]).service_order_id == mine.pk
