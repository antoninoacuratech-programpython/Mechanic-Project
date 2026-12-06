"""Regras de facturação interna e caixa.

- O documento de cobrança nasce de uma OS concluída, com retrato das linhas.
- Pagamentos parciais permitidos; cada pagamento tem recibo próprio.
- Nada se apaga: o pagamento estorna-se, o documento anula-se (com motivo) e
  um novo documento da mesma OS fica a substituí-lo (rectificação).
- A entrega do veículo exige o documento pago, salvo crédito autorizado pela Direcção.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import serializers

from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.models import Oficina
from apps.core.money import ZERO, money
from apps.core.services import next_document_number
from apps.service_orders.models import OrderStatus, ServiceOrder

from .models import OPEN_INVOICE, Invoice, InvoiceLine, InvoiceStatus, Payment

INVOICEABLE = (OrderStatus.CONCLUIDA, OrderStatus.ENTREGUE)


def _field_error(field: str, message: str) -> serializers.ValidationError:
    return serializers.ValidationError({field: [message]})


def _kz(value: Decimal) -> str:
    return f"{money(value):,.2f} Kz".replace(",", " ")


def _locked(invoice: Invoice) -> Invoice:
    return Invoice.objects.select_for_update().get(pk=invoice.pk)


def _ensure_open(invoice: Invoice) -> None:
    if invoice.status not in OPEN_INVOICE:
        raise DomainError(
            f"O documento {invoice.number} está {invoice.get_status_display().lower()}.",
            code="INVOICE_NOT_OPEN",
            details={"status": invoice.status},
        )


def active_invoice(order: ServiceOrder) -> Invoice | None:
    return order.invoices.exclude(status=InvoiceStatus.ANULADA).first()


def _refresh_balance(invoice: Invoice) -> None:
    paid = invoice.payments.filter(reversed_at__isnull=True).aggregate(s=Sum("amount"))["s"]
    invoice.paid_amount = money(paid or ZERO)
    if invoice.paid_amount >= invoice.total:
        invoice.status = InvoiceStatus.PAGA
    elif invoice.paid_amount > ZERO:
        invoice.status = InvoiceStatus.PARCIAL
    else:
        invoice.status = InvoiceStatus.EMITIDA
    invoice.save(update_fields=["paid_amount", "status", "updated_at"])


# --- Documento de cobrança --------------------------------------------------------


@transaction.atomic
def issue_invoice(
    *,
    order: ServiceOrder,
    due_date: date | None = None,
    notes: str = "",
    fiscal_number: str = "",
    actor=None,
    request=None,
) -> Invoice:
    order = (
        ServiceOrder.objects.select_for_update(of=("self",))
        .select_related("customer", "vehicle")
        .get(pk=order.pk)
    )
    if order.status not in INVOICEABLE:
        raise DomainError(
            "Só se cobra uma OS concluída (controlo de qualidade aprovado).",
            code="ORDER_NOT_COMPLETED",
            details={"status": order.status},
        )
    current = active_invoice(order)
    if current is not None:
        raise DomainError(
            f"A OS já tem o documento {current.number}. Anule-o para emitir outro.",
            code="INVOICE_EXISTS",
            details={"invoice": str(current.pk)},
        )
    items = list(order.items.all())
    if not items:
        raise DomainError("A OS não tem linhas para cobrar.", code="INVOICE_EMPTY")
    oficina = Oficina.get()
    customer, vehicle = order.customer, order.vehicle
    replaces = order.invoices.filter(status=InvoiceStatus.ANULADA, replaced_by__isnull=True).first()
    invoice = Invoice.objects.create(
        number=next_document_number(doc_type="invoice", prefix="DC"),
        service_order=order,
        customer=customer,
        issuer_name=oficina.legal_name or oficina.name,
        issuer_nif=oficina.nif,
        issuer_address=", ".join(p for p in (oficina.address, oficina.city) if p),
        customer_name=customer.name,
        customer_nif=customer.nif,
        customer_address=customer.address,
        vehicle_plate=vehicle.plate,
        vehicle_description=" ".join(p for p in (vehicle.make, vehicle.model) if p),
        subtotal=order.subtotal,
        discount_total=order.discount_total,
        tax_total=order.tax_total,
        total=order.total,
        due_date=due_date,
        notes=notes.strip(),
        fiscal_number=fiscal_number.strip(),
        issued_by=actor,
        replaces=replaces,
    )
    InvoiceLine.objects.bulk_create(
        InvoiceLine(
            invoice=invoice,
            item_type=item.item_type,
            description=item.description,
            quantity=item.quantity,
            unit_price=item.unit_price,
            discount=item.discount,
            tax_rate=item.tax_rate,
            line_subtotal=item.line_subtotal,
            line_tax=item.line_tax,
            line_total=item.line_total,
            position=position,
        )
        for position, item in enumerate(items)
    )
    _refresh_balance(invoice)  # total 0 (garantia, cortesia) fica logo pago
    audit(
        "invoice.issued",
        request=request,
        entity=invoice,
        changes={
            "service_order": order.number,
            "total": str(invoice.total),
            "replaces": replaces.number if replaces else None,
        },
    )
    return invoice


@transaction.atomic
def set_fiscal_number(*, invoice: Invoice, fiscal_number: str, actor=None, request=None) -> Invoice:
    invoice = _locked(invoice)
    if invoice.status == InvoiceStatus.ANULADA:
        raise DomainError("O documento está anulado.", code="INVOICE_NOT_OPEN")
    old = invoice.fiscal_number
    invoice.fiscal_number = fiscal_number.strip()
    invoice.save(update_fields=["fiscal_number", "updated_at"])
    audit(
        "invoice.fiscal_number",
        request=request,
        entity=invoice,
        changes={"from": old, "to": invoice.fiscal_number},
    )
    return invoice


@transaction.atomic
def cancel_invoice(*, invoice: Invoice, reason: str, actor=None, request=None) -> Invoice:
    """Anulação (Direcção). Com pagamentos válidos, estornam-se primeiro."""
    invoice = _locked(invoice)
    if invoice.status == InvoiceStatus.ANULADA:
        raise DomainError("O documento já está anulado.", code="INVOICE_NOT_OPEN")
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo da anulação.")
    if invoice.payments.filter(reversed_at__isnull=True).exists():
        raise DomainError(
            "Há pagamentos neste documento: estorne-os antes de o anular.",
            code="INVOICE_HAS_PAYMENTS",
        )
    invoice.status = InvoiceStatus.ANULADA
    invoice.cancel_reason = reason.strip()
    invoice.cancelled_by = actor
    invoice.cancelled_at = timezone.now()
    invoice.save()
    audit("invoice.cancelled", request=request, entity=invoice, changes={"reason": reason.strip()})
    return invoice


@transaction.atomic
def authorize_credit(
    *, invoice: Invoice, reason: str, due_date: date | None = None, actor=None, request=None
) -> Invoice:
    """A Direcção autoriza entregar o veículo com saldo em dívida."""
    invoice = _locked(invoice)
    _ensure_open(invoice)
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo do crédito.")
    invoice.credit_reason = reason.strip()
    invoice.credit_authorized_by = actor
    invoice.credit_authorized_at = timezone.now()
    if due_date is not None:
        invoice.due_date = due_date
    invoice.save()
    audit(
        "invoice.credit_authorized",
        request=request,
        entity=invoice,
        changes={"reason": invoice.credit_reason, "balance": str(invoice.balance)},
    )
    return invoice


# --- Pagamentos ---------------------------------------------------------------------


@transaction.atomic
def register_payment(
    *,
    invoice: Invoice,
    amount: Decimal,
    method: str,
    reference: str = "",
    notes: str = "",
    actor=None,
    request=None,
) -> Payment:
    invoice = _locked(invoice)
    _ensure_open(invoice)
    amount = money(amount)
    if amount <= ZERO:
        raise _field_error("amount", "O valor tem de ser positivo.")
    if amount > invoice.balance:
        raise DomainError(
            f"O valor excede o saldo em dívida ({_kz(invoice.balance)}).",
            code="PAYMENT_EXCEEDS_BALANCE",
            details={"balance": str(invoice.balance)},
        )
    payment = Payment.objects.create(
        number=next_document_number(doc_type="receipt", prefix="RC"),
        invoice=invoice,
        amount=amount,
        method=method,
        reference=reference.strip(),
        notes=notes.strip(),
        received_by=actor,
        received_at=timezone.now(),
    )
    _refresh_balance(invoice)
    audit(
        "payment.received",
        request=request,
        entity=payment,
        changes={"invoice": invoice.number, "amount": str(amount), "method": method},
    )
    return payment


@transaction.atomic
def reverse_payment(*, payment: Payment, reason: str, actor=None, request=None) -> Payment:
    """Estorno (Direcção): o recibo fica, marcado como estornado, e o saldo volta a abrir."""
    invoice = _locked(payment.invoice)
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.reversed_at is not None:
        raise DomainError("Este pagamento já foi estornado.", code="PAYMENT_ALREADY_REVERSED")
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo do estorno.")
    payment.reversed_at = timezone.now()
    payment.reversed_by = actor
    payment.reversal_reason = reason.strip()
    payment.save()
    _refresh_balance(invoice)
    audit(
        "payment.reversed",
        request=request,
        entity=payment,
        changes={"invoice": invoice.number, "amount": str(payment.amount), "reason": reason},
    )
    return payment


# --- Entrega e reabertura -----------------------------------------------------------


def ensure_deliverable(order: ServiceOrder) -> None:
    """A entrega exige o documento pago (ou crédito autorizado). OS a custo zero passam."""
    if order.total <= ZERO:
        return
    invoice = active_invoice(order)
    if invoice is None:
        raise DomainError(
            "Emita o documento de cobrança antes de entregar o veículo.",
            code="DELIVERY_NOT_INVOICED",
        )
    if invoice.status == InvoiceStatus.PAGA or invoice.credit_authorized_at is not None:
        return
    raise DomainError(
        f"Falta pagar {_kz(invoice.balance)} do documento {invoice.number}. "
        "Receba o pagamento ou peça à Direcção para autorizar a entrega a crédito.",
        code="DELIVERY_NOT_PAID",
        details={"invoice": str(invoice.pk), "balance": str(invoice.balance)},
    )


def ensure_reopenable(order: ServiceOrder) -> None:
    invoice = active_invoice(order)
    if invoice is not None:
        raise DomainError(
            f"A OS tem o documento de cobrança {invoice.number}: anule-o antes de reabrir.",
            code="ORDER_INVOICED",
        )


# --- Consultas de caixa --------------------------------------------------------------


def debts_by_customer():
    """Saldos em dívida por cliente (documentos por pagar ou pagos em parte)."""
    return (
        Invoice.objects.filter(status__in=OPEN_INVOICE)
        .values("customer_id", "customer_name")
        .annotate(
            invoices=Count("id"),
            total=Sum("total"),
            paid=Sum("paid_amount"),
            overdue=Count("id", filter=Q(due_date__lt=timezone.localdate())),
        )
        .order_by("customer_name")
    )


def cash_summary(day: date) -> dict:
    """Fecho de caixa do dia: recebido, estornado e líquido, por meio de pagamento."""
    received = (
        Payment.objects.filter(received_at__date=day)
        .values("method")
        .annotate(total=Sum("amount"), count=Count("id"))
    )
    reversed_ = (
        Payment.objects.filter(reversed_at__date=day)
        .values("method")
        .annotate(total=Sum("amount"), count=Count("id"))
    )
    methods: dict[str, dict] = {}
    for row in received:
        entry = methods.setdefault(row["method"], {"received": ZERO, "reversed": ZERO, "count": 0})
        entry["received"] = money(row["total"])
        entry["count"] = row["count"]
    for row in reversed_:
        entry = methods.setdefault(row["method"], {"received": ZERO, "reversed": ZERO, "count": 0})
        entry["reversed"] = money(row["total"])
    rows = [
        {"method": method, **values, "net": values["received"] - values["reversed"]}
        for method, values in sorted(methods.items())
    ]
    return {
        "date": day,
        "methods": rows,
        "received": sum((r["received"] for r in rows), ZERO),
        "reversed": sum((r["reversed"] for r in rows), ZERO),
        "net": sum((r["net"] for r in rows), ZERO),
    }
