"""Relatórios por perfil, num período [de, até] (datas inclusivas, hora local).

Cada relatório lê poucas consultas agregadas; nada aqui altera dados.
"""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.utils import timezone

from apps.billing.models import OPEN_INVOICE, Invoice, InvoiceStatus, Payment, PaymentMethod
from apps.core.money import ZERO, money
from apps.hr.services import day_range, labour_by_mechanic
from apps.inventory.models import MovementType, Part, ReferenceType, StockMovement
from apps.mechanics.models import Mechanic
from apps.purchasing.models import GoodsReceiptItem
from apps.service_orders.models import (
    OrderStatus,
    QualityCheck,
    QualityResult,
    Quote,
    QuoteStatus,
    ServiceOrder,
    ServiceOrderStatusHistory,
    ServiceOrderTask,
    TaskStatus,
)

MONEY = DecimalField(max_digits=18, decimal_places=2)


def _sum(value) -> Decimal:
    return money(value or ZERO)


def financial(start: date, end: date) -> dict:
    since, until = day_range(start, end)
    issued = Invoice.objects.filter(created_at__gte=since, created_at__lt=until)
    docs = issued.aggregate(
        count=Count("id", filter=~Q(status=InvoiceStatus.ANULADA)),
        amount=Sum("total", filter=~Q(status=InvoiceStatus.ANULADA)),
        cancelled=Count("id", filter=Q(status=InvoiceStatus.ANULADA)),
        without_fiscal=Count("id", filter=~Q(status=InvoiceStatus.ANULADA) & Q(fiscal_number="")),
    )
    received = dict(
        Payment.objects.filter(received_at__gte=since, received_at__lt=until)
        .values_list("method")
        .annotate(total=Sum("amount"))
    )
    reversed_ = dict(
        Payment.objects.filter(reversed_at__gte=since, reversed_at__lt=until)
        .values_list("method")
        .annotate(total=Sum("amount"))
    )
    methods = [
        {
            "method": method,
            "method_label": label,
            "received": _sum(received.get(method)),
            "reversed": _sum(reversed_.get(method)),
            "net": _sum(received.get(method)) - _sum(reversed_.get(method)),
        }
        for method, label in PaymentMethod.choices
        if method in received or method in reversed_
    ]
    debts = Invoice.objects.filter(status__in=OPEN_INVOICE).aggregate(
        balance=Sum(F("total") - F("paid_amount")),
        overdue=Sum(F("total") - F("paid_amount"), filter=Q(due_date__lt=timezone.localdate())),
        count=Count("id"),
    )
    return {
        "invoices_issued": docs["count"],
        "invoiced_total": _sum(docs["amount"]),
        "invoices_cancelled": docs["cancelled"],
        "invoices_without_fiscal_number": docs["without_fiscal"],
        "methods": methods,
        "received_net": sum((m["net"] for m in methods), ZERO),
        "debts_count": debts["count"],
        "debts_total": _sum(debts["balance"]),
        "debts_overdue": _sum(debts["overdue"]),
    }


def orders(start: date, end: date) -> dict:
    since, until = day_range(start, end)
    in_range = Q(received_at__gte=since, received_at__lt=until)
    counts = ServiceOrder.objects.aggregate(
        opened=Count("id", filter=in_range),
        completed=Count("id", filter=Q(completed_at__gte=since, completed_at__lt=until)),
        delivered=Count("id", filter=Q(delivered_at__gte=since, delivered_at__lt=until)),
        delivered_total=Sum("total", filter=Q(delivered_at__gte=since, delivered_at__lt=until)),
    )
    cancelled = ServiceOrderStatusHistory.objects.filter(
        to_status=OrderStatus.CANCELADA, created_at__gte=since, created_at__lt=until
    ).count()
    durations = [
        (completed - received).total_seconds()
        for received, completed in ServiceOrder.objects.filter(
            completed_at__gte=since, completed_at__lt=until
        ).values_list("received_at", "completed_at")
    ]
    open_now = dict(
        ServiceOrder.objects.exclude(status__in=(OrderStatus.ENTREGUE, OrderStatus.CANCELADA))
        .values_list("status")
        .annotate(n=Count("id"))
    )
    quotes = Quote.objects.aggregate(
        created=Count("id", filter=Q(created_at__gte=since, created_at__lt=until)),
        approved=Count(
            "id",
            filter=Q(status=QuoteStatus.APROVADO, decided_at__gte=since, decided_at__lt=until),
        ),
        rejected=Count(
            "id",
            filter=Q(status=QuoteStatus.REJEITADO, decided_at__gte=since, decided_at__lt=until),
        ),
    )
    decided = quotes["approved"] + quotes["rejected"]
    checks = QualityCheck.objects.filter(created_at__gte=since, created_at__lt=until).aggregate(
        approved=Count("id", filter=Q(result=QualityResult.APROVADO)),
        rejected=Count("id", filter=Q(result=QualityResult.REPROVADO)),
    )
    return {
        "opened": counts["opened"],
        "completed": counts["completed"],
        "delivered": counts["delivered"],
        "delivered_total": _sum(counts["delivered_total"]),
        "cancelled": cancelled,
        "average_days_to_complete": (
            round(sum(durations) / len(durations) / 86400, 1) if durations else None
        ),
        "open_by_status": [
            {"status": status, "status_label": label, "count": open_now[status]}
            for status, label in OrderStatus.choices
            if open_now.get(status)
        ],
        "quotes_created": quotes["created"],
        "quotes_approved": quotes["approved"],
        "quotes_rejected": quotes["rejected"],
        "quote_approval_rate": round(quotes["approved"] * 100 / decided, 1) if decided else None,
        "quality_approved": checks["approved"],
        "quality_rejected": checks["rejected"],
    }


def productivity(start: date, end: date, *, mechanic: Mechanic | None = None) -> list[dict]:
    """Por mecânico: tarefas concluídas, horas, OS entregues e mão-de-obra repartida."""
    since, until = day_range(start, end)
    mechanics = Mechanic.objects.order_by("full_name")
    if mechanic is not None:
        mechanics = mechanics.filter(pk=mechanic.pk)
    tasks = {
        row[0]: row[1:]
        for row in ServiceOrderTask.objects.filter(
            status=TaskStatus.CONCLUIDA, finished_at__gte=since, finished_at__lt=until
        )
        .values_list("mechanic_id")
        .annotate(n=Count("id"), seconds=Sum("worked_seconds"))
    }
    rejected: dict = defaultdict(int)
    for _order_id, mechanic_id in (
        ServiceOrderTask.objects.filter(
            service_order__quality_checks__result=QualityResult.REPROVADO,
            service_order__quality_checks__created_at__gte=since,
            service_order__quality_checks__created_at__lt=until,
        )
        .values_list("service_order_id", "mechanic_id")
        .distinct()
    ):
        rejected[mechanic_id] += 1
    labour = labour_by_mechanic(start, end)
    rows = []
    for m in mechanics:
        done, seconds = tasks.get(m.pk, (0, 0))
        work = labour.get(str(m.pk), {})
        if not (done or work or m.is_active):
            continue
        rows.append(
            {
                "mechanic": m.pk,
                "name": m.full_name,
                "tasks_completed": done,
                "hours_worked": round((seconds or 0) / 3600, 1),
                "orders_delivered": work.get("orders", 0),
                "labour": work.get("labour", ZERO),
                "quality_rejections": rejected.get(m.pk, 0),
            }
        )
    return rows


def inventory(start: date, end: date) -> dict:
    since, until = day_range(start, end)
    value = ExpressionWrapper(F("quantity") * F("average_cost"), output_field=MONEY)
    stock = Part.objects.filter(is_active=True).aggregate(
        value=Sum(value, filter=Q(quantity__gt=0)),
        parts=Count("id"),
        below_min=Count("id", filter=Q(min_stock__gt=0, quantity__lt=F("min_stock"))),
    )
    movements = StockMovement.objects.filter(created_at__gte=since, created_at__lt=until)
    line_value = ExpressionWrapper(F("quantity") * F("unit_cost"), output_field=MONEY)
    consumed = (
        movements.filter(
            reference_type=ReferenceType.SERVICE_ORDER_ITEM,
            movement_type__in=(MovementType.SAIDA, MovementType.DEVOLUCAO),
        )
        .values("part_id", "part__sku", "part__name", "part__unit")
        .annotate(
            out=Sum("quantity", filter=Q(movement_type=MovementType.SAIDA)),
            back=Sum("quantity", filter=Q(movement_type=MovementType.DEVOLUCAO)),
            cost_out=Sum(line_value, filter=Q(movement_type=MovementType.SAIDA)),
            cost_back=Sum(line_value, filter=Q(movement_type=MovementType.DEVOLUCAO)),
        )
    )
    top = sorted(
        (
            {
                "part": row["part_id"],
                "sku": row["part__sku"],
                "name": row["part__name"],
                "unit": row["part__unit"],
                "quantity": (row["out"] or 0) - (row["back"] or 0),
                "cost": _sum(row["cost_out"]) - _sum(row["cost_back"]),
            }
            for row in consumed
        ),
        key=lambda r: r["cost"],
        reverse=True,
    )
    adjustments = movements.aggregate(
        losses=Sum(line_value, filter=Q(movement_type=MovementType.AJUSTE_NEG)),
        gains=Sum(line_value, filter=Q(movement_type=MovementType.AJUSTE_POS)),
    )
    purchases = GoodsReceiptItem.objects.filter(
        receipt__created_at__gte=since, receipt__created_at__lt=until
    ).aggregate(total=Sum(ExpressionWrapper(F("quantity") * F("unit_cost"), output_field=MONEY)))
    return {
        "stock_value": _sum(stock["value"]),
        "active_parts": stock["parts"],
        "parts_below_min": stock["below_min"],
        "consumed_cost": sum((r["cost"] for r in top), ZERO),
        "top_consumed": top[:10],
        "purchases_received": _sum(purchases["total"]),
        "adjustment_losses": _sum(adjustments["losses"]),
        "adjustment_gains": _sum(adjustments["gains"]),
    }
