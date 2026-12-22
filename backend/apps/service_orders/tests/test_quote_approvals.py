"""Aprovações do orçamento: limite de desconto, comprovativo e início excepcional."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import Role
from apps.core.models import AuditLog
from apps.customers.tests.factories import CustomerFactory
from apps.service_orders.models import OrderStatus, ServiceOrder
from apps.vehicles.tests.factories import VehicleFactory

pytestmark = pytest.mark.django_db

QUOTES = reverse("service_orders:quote-list")
ORDERS = reverse("service_orders:order-list")
TASKS = reverse("service_orders:task-list")
PDF = b"%PDF-1.4\n" + b"0" * 200


@pytest.fixture(autouse=True)
def media(settings, tmp_path, oficina):
    settings.MEDIA_ROOT = tmp_path


def quote_url(quote_id, name="detail"):
    return reverse(f"service_orders:quote-{name}", kwargs={"pk": quote_id})


def order_url(order_id, name="detail"):
    return reverse(f"service_orders:order-{name}", kwargs={"pk": order_id})


def code(response):
    return response.json()["error"]["code"]


def line(discount="0"):
    # Valor bruto 10 000: o desconto em Kz é também a percentagem × 100.
    return {
        "item_type": "LABOUR",
        "description": "Revisão",
        "quantity": "1",
        "unit_price": "10000.00",
        "discount": discount,
    }


@pytest.fixture
def parties():
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer, current_mileage=5_000)
    return {"customer": str(customer.pk), "vehicle": str(vehicle.pk)}


@pytest.fixture
def quote(as_role, parties):
    """Orçamento com 10 % de desconto, criado pela Recepção (limite 5 %)."""
    response = as_role(Role.RECEPTIONIST).post(
        QUOTES, {**parties, "items": [line("1000")]}, format="json"
    )
    assert response.status_code == 201, response.json()
    return response.json()


# --- Limite de desconto ------------------------------------------------------------


def test_discount_percent_is_shown_on_the_quote(quote):
    assert quote["discount_percent"] == "10.00"
    assert quote["discount_approval"] == ""


def test_discount_within_limit_is_sent_without_approval(as_role, parties):
    client = as_role(Role.RECEPTIONIST)
    quote = client.post(QUOTES, {**parties, "items": [line("500")]}, format="json").json()

    response = client.post(quote_url(quote["id"], "send"))

    assert response.status_code == 200, response.json()
    assert response.json()["status"] == "ENVIADO"


def test_discount_above_limit_needs_manager_approval(as_role, quote):
    client = as_role(Role.RECEPTIONIST)

    blocked = client.post(quote_url(quote["id"], "send"))

    assert blocked.status_code == 409
    assert code(blocked) == "DISCOUNT_APPROVAL_REQUIRED"
    assert blocked.json()["error"]["details"] == {"percent": "10.00", "limit": "5.00"}


def test_manager_has_no_discount_limit(as_role, parties):
    client = as_role(Role.MANAGER)
    quote = client.post(QUOTES, {**parties, "items": [line("4000")]}, format="json").json()

    assert client.post(quote_url(quote["id"], "send")).status_code == 200


def test_approved_discount_unlocks_sending(as_role, quote):
    reception = as_role(Role.RECEPTIONIST)
    requested = reception.post(
        quote_url(quote["id"], "request-discount"), {"note": "Cliente antigo"}, format="json"
    )
    assert requested.status_code == 200, requested.json()
    assert requested.json()["discount_approval"] == "PENDENTE"
    assert requested.json()["discount_requested_by"]

    pending = as_role(Role.MANAGER).get(QUOTES, {"discount_approval": "PENDENTE"}).json()
    assert [q["id"] for q in pending["results"]] == [quote["id"]]

    decided = as_role(Role.MANAGER).post(
        quote_url(quote["id"], "decide-discount"), {"approve": True}, format="json"
    )
    assert decided.status_code == 200, decided.json()
    assert decided.json()["discount_approval"] == "APROVADO"
    assert decided.json()["discount_approved_percent"] == "10.00"

    sent = reception.post(quote_url(quote["id"], "send"))
    assert sent.status_code == 200, sent.json()
    assert AuditLog.objects.filter(action="quote.discount_approved").exists()


def test_raising_the_discount_after_approval_needs_new_approval(as_role, quote):
    reception = as_role(Role.RECEPTIONIST)
    reception.post(quote_url(quote["id"], "request-discount"), format="json")
    as_role(Role.MANAGER).post(
        quote_url(quote["id"], "decide-discount"), {"approve": True}, format="json"
    )

    reception.patch(quote_url(quote["id"]), {"items": [line("2000")]}, format="json")
    response = reception.post(quote_url(quote["id"], "send"))

    assert code(response) == "DISCOUNT_APPROVAL_REQUIRED"


def test_rejected_discount_needs_a_reason_and_keeps_blocking(as_role, quote):
    reception = as_role(Role.RECEPTIONIST)
    manager = as_role(Role.MANAGER)
    reception.post(quote_url(quote["id"], "request-discount"), format="json")
    decide = quote_url(quote["id"], "decide-discount")

    no_reason = manager.post(decide, {"approve": False}, format="json")
    rejected = manager.post(decide, {"approve": False, "note": "Margem baixa"}, format="json")

    assert no_reason.status_code == 400
    assert rejected.json()["discount_approval"] == "REJEITADO"
    assert code(reception.post(quote_url(quote["id"], "send"))) == "DISCOUNT_APPROVAL_REQUIRED"


def test_requester_cannot_approve_own_discount(as_role, parties):
    manager = as_role(Role.MANAGER)
    quote = manager.post(QUOTES, {**parties, "items": [line("1000")]}, format="json").json()
    manager.post(quote_url(quote["id"], "request-discount"), format="json")

    response = manager.post(
        quote_url(quote["id"], "decide-discount"), {"approve": True}, format="json"
    )

    assert response.status_code == 403
    assert code(response) == "SELF_APPROVAL_NOT_ALLOWED"


def test_request_rules(as_role, parties, quote):
    reception = as_role(Role.RECEPTIONIST)
    plain = reception.post(QUOTES, {**parties, "items": [line()]}, format="json").json()
    reception.post(quote_url(quote["id"], "request-discount"), format="json")

    no_discount = reception.post(quote_url(plain["id"], "request-discount"), format="json")
    twice = reception.post(quote_url(quote["id"], "request-discount"), format="json")
    no_request = as_role(Role.MANAGER).post(
        quote_url(plain["id"], "decide-discount"), {"approve": True}, format="json"
    )

    assert code(no_discount) == "NO_DISCOUNT"
    assert code(twice) == "DISCOUNT_ALREADY_REQUESTED"
    assert code(no_request) == "NO_DISCOUNT_REQUEST"


@pytest.mark.parametrize("role", [Role.RECEPTIONIST, Role.WORKSHOP_CHIEF, Role.CASHIER])
def test_only_direction_decides_discounts(as_role, quote, role):
    as_role(Role.RECEPTIONIST).post(quote_url(quote["id"], "request-discount"), format="json")

    response = as_role(role).post(
        quote_url(quote["id"], "decide-discount"), {"approve": True}, format="json"
    )

    assert response.status_code == 403


def test_member_discount_limit_is_managed_by_direction(as_role, receptionist_user):
    member = reverse("accounts:member-detail", kwargs={"pk": receptionist_user.pk})

    response = as_role(Role.MANAGER).patch(member, {"discount_limit": "7.5"}, format="json")

    assert response.status_code == 200, response.json()
    receptionist_user.refresh_from_db()
    assert str(receptionist_user.discount_limit) == "7.50"


# --- Decisão do cliente e comprovativo ---------------------------------------------


@pytest.fixture
def sent(as_role, parties):
    client = as_role(Role.RECEPTIONIST)
    quote = client.post(QUOTES, {**parties, "items": [line()]}, format="json").json()
    client.post(quote_url(quote["id"], "send"))
    return quote


def test_workshop_confirms_a_draft_without_the_customer(as_role, parties):
    """O cliente não tem acesso ao sistema: a oficina confirma e o valor entra na OS."""
    client = as_role(Role.RECEPTIONIST)
    order = client.post(ORDERS, {**parties, "mileage_in": 6000}, format="json").json()
    quote = client.post(
        QUOTES, {"service_order": order["id"], "items": [line()]}, format="json"
    ).json()

    confirmed = client.post(quote_url(quote["id"], "decide"), {"approve": True}, format="json")
    detail = client.get(order_url(order["id"])).json()

    assert confirmed.status_code == 200, confirmed.json()
    assert confirmed.json()["status"] == "APROVADO"
    assert confirmed.json()["decided_by_name"]  # quem confirmou na oficina
    assert detail["status"] == OrderStatus.APROVADA
    assert detail["total"] == confirmed.json()["total"] != "0.00"


def test_confirming_additional_work_does_not_stop_the_order(as_role, parties):
    client = as_role(Role.RECEPTIONIST)
    order = client.post(ORDERS, {**parties, "mileage_in": 6000}, format="json").json()
    ServiceOrder.objects.filter(pk=order["id"]).update(status=OrderStatus.EM_EXECUCAO)
    quote = client.post(
        QUOTES, {"service_order": order["id"], "items": [line()]}, format="json"
    ).json()
    client.post(quote_url(quote["id"], "decide"), {"approve": True}, format="json")

    saved = ServiceOrder.objects.get(pk=order["id"])
    assert saved.status == OrderStatus.EM_EXECUCAO
    assert saved.items.count() == 1


def test_confirming_a_draft_keeps_the_guards(as_role, parties, quote):
    client = as_role(Role.RECEPTIONIST)
    empty = client.post(QUOTES, {**parties, "items": []}, format="json").json()

    def decide(quote_id, role=Role.RECEPTIONIST):
        return as_role(role).post(quote_url(quote_id, "decide"), {"approve": True}, format="json")

    assert code(decide(empty["id"])) == "QUOTE_EMPTY"
    assert code(decide(quote["id"])) == "DISCOUNT_APPROVAL_REQUIRED"  # 10 % > limite de 5 %
    assert decide(quote["id"], Role.MECHANIC).status_code == 403


def test_draft_can_be_rejected_with_a_reason(as_role, parties):
    client = as_role(Role.RECEPTIONIST)
    quote = client.post(QUOTES, {**parties, "items": [line()]}, format="json").json()
    rejected = client.post(
        quote_url(quote["id"], "decide"), {"approve": False, "reason": "Desistiu"}, format="json"
    )
    assert rejected.json()["status"] == "REJEITADO"


def test_decision_proof_is_stored_once_after_the_decision(as_role, sent):
    client = as_role(Role.RECEPTIONIST)
    proof = quote_url(sent["id"], "decision-proof")

    def pdf():
        return SimpleUploadedFile("aceite.pdf", PDF, content_type="application/pdf")

    early = client.post(proof, {"file": pdf()}, format="multipart")
    client.post(
        quote_url(sent["id"], "decide"),
        {"approve": True, "channel": "WHATSAPP", "decided_by_name": "Ana"},
        format="json",
    )
    stored = client.post(proof, {"file": pdf()}, format="multipart")
    again = client.post(proof, {"file": pdf()}, format="multipart")
    content = as_role(Role.CASHIER).get(proof)

    assert code(early) == "QUOTE_NOT_DECIDED"
    assert stored.status_code == 200, stored.json()
    assert stored.json()["decision_proof_content_type"] == "application/pdf"
    assert code(again) == "PROOF_ALREADY_STORED"
    assert content.status_code == 200
    assert content["Content-Type"] == "application/pdf"


def test_missing_proof_is_404(as_role, sent):
    assert (
        as_role(Role.RECEPTIONIST).get(quote_url(sent["id"], "decision-proof")).status_code == 404
    )


# --- Início excepcional ------------------------------------------------------------


@pytest.fixture
def order(as_role, parties):
    response = as_role(Role.RECEPTIONIST).post(
        ORDERS, {**parties, "mileage_in": 5_100}, format="json"
    )
    assert response.status_code == 201, response.json()
    return response.json()


def test_direction_authorizes_exceptional_start(as_role, mechanic_user, order):
    response = as_role(Role.MANAGER).post(
        order_url(order["id"], "exceptional-start"),
        {"reason": "Viatura de emergência médica"},
        format="json",
    )

    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["status"] == OrderStatus.APROVADA
    assert body["exceptional_start_reason"] == "Viatura de emergência médica"
    assert body["exceptional_start_by"]
    assert "Início excepcional" in body["history"][-1]["reason"]
    assert AuditLog.objects.filter(action="service_order.exceptional_start").exists()

    # A partir daqui segue o fluxo normal: o Chefe atribui tarefas.
    task = as_role(Role.WORKSHOP_CHIEF).post(
        TASKS,
        {
            "service_order": order["id"],
            "mechanic": str(mechanic_user.mechanic_profile.pk),
            "title": "Reboque",
        },
        format="json",
    )
    assert task.status_code == 201, task.json()


def test_exceptional_start_rules(as_role, order):
    manager = as_role(Role.MANAGER)
    start = order_url(order["id"], "exceptional-start")

    no_reason = manager.post(start, {"reason": ""}, format="json")
    manager.post(start, {"reason": "Urgente"}, format="json")
    twice = manager.post(start, {"reason": "Urgente"}, format="json")

    assert no_reason.status_code == 400
    assert code(twice) == "INVALID_TRANSITION"
    assert ServiceOrder.objects.get(pk=order["id"]).status == OrderStatus.APROVADA


@pytest.mark.parametrize("role", [Role.RECEPTIONIST, Role.WORKSHOP_CHIEF])
def test_only_direction_authorizes_exceptions(as_role, order, role):
    response = as_role(role).post(
        order_url(order["id"], "exceptional-start"), {"reason": "Urgente"}, format="json"
    )

    assert response.status_code == 403


def test_status_filter_accepts_a_list(as_role, parties, quote):
    client = as_role(Role.RECEPTIONIST)
    sent = client.post(QUOTES, {**parties, "items": [line()]}, format="json").json()
    client.post(quote_url(sent["id"], "send"))

    response = client.get(QUOTES, {"status": "RASCUNHO,ENVIADO"}).json()

    assert {q["id"] for q in response["results"]} == {quote["id"], sent["id"]}
