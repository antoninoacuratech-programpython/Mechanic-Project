"""Facturação interna e caixa: documento, pagamentos parciais, estorno, anulação, entrega."""

from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.billing.models import Invoice, InvoiceStatus, Payment
from apps.core.models import AuditLog
from apps.core.money import line_amounts
from apps.service_orders.models import OrderStatus, ServiceOrderItem
from apps.service_orders.tests.factories import ServiceOrderFactory

pytestmark = pytest.mark.django_db

INVOICES = reverse("billing:invoice-list")
PAYMENTS = reverse("billing:payment-list")


def inv_url(pk, name="detail"):
    return reverse(f"billing:invoice-{name}", kwargs={"pk": pk})


def pay_url(pk, name="detail"):
    return reverse(f"billing:payment-{name}", kwargs={"pk": pk})


def order_url(pk, name):
    return reverse(f"service_orders:order-{name}", kwargs={"pk": pk})


def code(response):
    return response.json()["error"]["code"]


def make_order(status=OrderStatus.CONCLUIDA, prices=("10000", "2500")):
    order = ServiceOrderFactory(status=status)
    subtotal = tax = Decimal("0")
    for position, price in enumerate(prices):
        base, line_tax, total = line_amounts(Decimal("1"), Decimal(price), Decimal("0"), 14)
        ServiceOrderItem.objects.create(
            service_order=order,
            item_type="LABOUR",
            description=f"Serviço {position}",
            quantity=1,
            unit_price=Decimal(price),
            tax_rate=14,
            line_subtotal=base,
            line_tax=line_tax,
            line_total=total,
            position=position,
        )
        subtotal += base
        tax += line_tax
    order.subtotal, order.tax_total, order.total = subtotal, tax, subtotal + tax
    order.save()
    return order


@pytest.fixture
def order(oficina):
    return make_order()


@pytest.fixture
def cashier(as_role):
    return as_role(Role.CASHIER)


def issue(client, order, **extra):
    return client.post(INVOICES, {"service_order": str(order.pk), **extra}, format="json")


def pay(client, invoice_id, amount, method="NUMERARIO"):
    return client.post(
        inv_url(invoice_id, "pay"), {"amount": amount, "method": method}, format="json"
    )


def test_issue_snapshots_the_order(cashier, order, oficina):
    oficina.name = "Oficina Teste"
    oficina.nif = "5000000000"
    oficina.save()

    response = issue(cashier, order, fiscal_number="FT A/12")

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["number"].startswith("DC-")
    assert body["status"] == "EMITIDA"
    assert body["total"] == "14250.00"
    assert body["balance"] == "14250.00"
    assert body["issuer_nif"] == "5000000000"
    assert body["customer_name"] == order.customer.name
    assert body["vehicle_plate"] == order.vehicle.plate
    assert body["fiscal_number"] == "FT A/12"
    assert [line["description"] for line in body["lines"]] == ["Serviço 0", "Serviço 1"]
    # O documento não muda se a OS mudar depois.
    order.items.update(description="Alterado")
    detail = cashier.get(inv_url(body["id"])).json()
    assert detail["lines"][0]["description"] == "Serviço 0"


def test_only_completed_orders_are_invoiced(cashier, oficina):
    order = make_order(status=OrderStatus.EM_EXECUCAO)

    assert code(issue(cashier, order)) == "ORDER_NOT_COMPLETED"


def test_one_active_invoice_per_order(cashier, order):
    issue(cashier, order)

    assert code(issue(cashier, order)) == "INVOICE_EXISTS"


def test_partial_payments_until_paid(cashier, order):
    invoice = issue(cashier, order).json()

    first = pay(cashier, invoice["id"], "4250.00")
    assert first.status_code == 201, first.json()
    assert first.json()["status"] == "PARCIAL"
    assert first.json()["balance"] == "10000.00"

    over = pay(cashier, invoice["id"], "10000.01")
    assert code(over) == "PAYMENT_EXCEEDS_BALANCE"

    second = pay(cashier, invoice["id"], "10000", method="MULTICAIXA")
    body = second.json()
    assert body["status"] == "PAGA"
    assert body["balance"] == "0.00"
    numbers = [p["number"] for p in body["payments"]]
    assert len(set(numbers)) == 2
    assert all(n.startswith("RC-") for n in numbers)
    assert code(pay(cashier, invoice["id"], "1")) == "INVOICE_NOT_OPEN"
    assert AuditLog.objects.filter(action="payment.received").count() == 2


def test_payment_must_be_positive(cashier, order):
    invoice = issue(cashier, order).json()

    assert pay(cashier, invoice["id"], "0").status_code == 400


def test_reversal_keeps_the_receipt_and_reopens_the_balance(as_role, cashier, order):
    invoice = issue(cashier, order).json()
    payment = pay(cashier, invoice["id"], "14250").json()["payments"][0]

    assert cashier.post(pay_url(payment["id"], "reverse"), {"reason": "x"}).status_code == 403
    manager = as_role(Role.MANAGER)
    assert manager.post(pay_url(payment["id"], "reverse"), {"reason": ""}).status_code == 400
    reversed_ = manager.post(pay_url(payment["id"], "reverse"), {"reason": "Cartão recusado"})

    assert reversed_.status_code == 200, reversed_.json()
    assert reversed_.json()["reversed_by"]
    assert Payment.objects.count() == 1  # nunca se apaga
    detail = cashier.get(inv_url(invoice["id"])).json()
    assert detail["status"] == "EMITIDA"
    assert detail["paid_amount"] == "0.00"
    again = manager.post(pay_url(payment["id"], "reverse"), {"reason": "outra vez"})
    assert code(again) == "PAYMENT_ALREADY_REVERSED"


def test_cancel_needs_reversed_payments_and_a_reason(as_role, cashier, order):
    invoice = issue(cashier, order).json()
    payment = pay(cashier, invoice["id"], "1000").json()["payments"][0]
    manager = as_role(Role.MANAGER)

    assert code(manager.post(inv_url(invoice["id"], "cancel"), {"reason": "Erro"})) == (
        "INVOICE_HAS_PAYMENTS"
    )
    manager.post(pay_url(payment["id"], "reverse"), {"reason": "Devolvido"})
    assert manager.post(inv_url(invoice["id"], "cancel"), {"reason": ""}).status_code == 400
    cancelled = manager.post(inv_url(invoice["id"], "cancel"), {"reason": "NIF errado"})

    assert cancelled.json()["status"] == "ANULADA"
    assert cancelled.json()["cancel_reason"] == "NIF errado"


def test_rectification_replaces_the_cancelled_document(as_role, cashier, order):
    first = issue(cashier, order).json()
    as_role(Role.MANAGER).post(inv_url(first["id"], "cancel"), {"reason": "NIF errado"})

    second = issue(cashier, order).json()

    assert second["replaces_number"] == first["number"]
    assert cashier.get(inv_url(first["id"])).json()["replaced_by_number"] == second["number"]
    assert Invoice.objects.filter(service_order=order).count() == 2


def test_fiscal_number_can_be_recorded_later(cashier, order):
    invoice = issue(cashier, order).json()

    response = cashier.post(inv_url(invoice["id"], "fiscal-number"), {"fiscal_number": "FR 9"})

    assert response.json()["fiscal_number"] == "FR 9"
    assert AuditLog.objects.filter(action="invoice.fiscal_number").exists()


def test_delivery_requires_payment_or_authorised_credit(as_role, cashier, order):
    reception = as_role(Role.RECEPTIONIST)
    deliver = order_url(order.pk, "transition")

    assert code(reception.post(deliver, {"to": "ENTREGUE"})) == "DELIVERY_NOT_INVOICED"
    invoice = issue(cashier, order).json()
    pay(cashier, invoice["id"], "4250")
    blocked = reception.post(deliver, {"to": "ENTREGUE"})
    assert code(blocked) == "DELIVERY_NOT_PAID"
    assert blocked.json()["error"]["details"]["balance"] == "10000.00"

    assert cashier.post(inv_url(invoice["id"], "credit"), {"reason": "x"}).status_code == 403
    credit = as_role(Role.MANAGER).post(
        inv_url(invoice["id"], "credit"),
        {"reason": "Cliente frotista, paga a 30 dias", "due_date": "2027-01-04"},
        format="json",
    )
    assert credit.json()["credit_authorized"] is True

    delivered = reception.post(deliver, {"to": "ENTREGUE"})
    assert delivered.json()["status"] == "ENTREGUE"
    # A dívida continua a contar.
    debts = cashier.get(reverse("billing:invoice-debts")).json()
    assert debts[0]["balance"] == "10000.00"


def test_free_orders_are_delivered_without_a_document(as_role, oficina):
    order = make_order(prices=())

    delivered = as_role(Role.RECEPTIONIST).post(
        order_url(order.pk, "transition"), {"to": "ENTREGUE"}
    )

    assert delivered.json()["status"] == "ENTREGUE"


def test_reopen_needs_the_document_cancelled_first(as_role, cashier, order):
    issue(cashier, order)

    response = as_role(Role.ADMIN).post(order_url(order.pk, "reopen"), {"reason": "Ruído"})

    assert code(response) == "ORDER_INVOICED"


def test_cash_summary_by_method(as_role, cashier, order, oficina):
    invoice = issue(cashier, order).json()
    pay(cashier, invoice["id"], "4000")
    cash = pay(cashier, invoice["id"], "250").json()["payments"][-1]
    pay(cashier, invoice["id"], "1000", method="MULTICAIXA")
    as_role(Role.MANAGER).post(pay_url(cash["id"], "reverse"), {"reason": "Engano"})

    summary = cashier.get(reverse("billing:payment-summary")).json()

    by_method = {row["method"]: row for row in summary["methods"]}
    assert by_method["NUMERARIO"]["received"] == "4250.00"
    assert by_method["NUMERARIO"]["reversed"] == "250.00"
    assert by_method["NUMERARIO"]["net"] == "4000.00"
    assert summary["net"] == "5000.00"
    today = timezone.localdate().isoformat()
    assert cashier.get(PAYMENTS, {"date": today}).json()["count"] == 3


@pytest.mark.parametrize(
    "role,allowed",
    [
        (Role.RECEPTIONIST, False),
        (Role.MECHANIC, False),
        (Role.WAREHOUSE, False),
        (Role.MANAGER, True),
    ],
)
def test_who_issues_and_receives(as_role, order, role, allowed):
    response = issue(as_role(role), order)

    assert (response.status_code == 201) is allowed


def test_reception_sees_but_mechanic_does_not(as_role, cashier, order):
    issue(cashier, order)

    assert as_role(Role.RECEPTIONIST).get(INVOICES).json()["count"] == 1
    assert as_role(Role.MECHANIC).get(INVOICES).status_code == 403


def test_status_values():
    assert set(InvoiceStatus.values) == {"EMITIDA", "PARCIAL", "PAGA", "ANULADA"}


def test_order_list_shows_billing_state(as_role, cashier, order):
    orders = reverse("service_orders:order-list")
    reception = as_role(Role.RECEPTIONIST)

    assert reception.get(orders, {"invoiced": "false"}).json()["count"] == 1
    assert reception.get(orders).json()["results"][0]["billing"] is None
    invoice = issue(cashier, order).json()
    pay(cashier, invoice["id"], "250")

    row = reception.get(orders).json()["results"][0]
    assert row["billing"] == {
        "status": "PARCIAL",
        "balance": "14000.00",
        "credit_authorized": False,
    }
    assert reception.get(orders, {"invoiced": "false"}).json()["count"] == 0
