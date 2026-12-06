"""Indicadores dos painéis (Administrador, Recepção, Mecânico).

Eficiência: cada tabela é lida **uma única vez** por painel com agregação condicional
(`COUNT(...) FILTER (WHERE ...)` / `SUM(...) FILTER (...)`), em vez de uma consulta por
cartão. O painel do Administrador passa de 13 consultas para 5; o da Recepção de 8
para 3.

Só usa dados que existem na Etapa 1 (orçamentos, OS, estoque, clientes, mecânicos).
Os cartões financeiros (entradas, saídas, saldo, comissões) chegam na Etapa 2.
"""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal

from django.db.models import Count, DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.customers.models import Customer
from apps.inventory.models import Part
from apps.mechanics.models import Mechanic
from apps.mechanics.selectors import mechanic_for_user
from apps.service_orders.models import (
    OrderStatus,
    Quote,
    QuoteStatus,
    ServiceOrder,
    ServiceOrderTask,
    TaskStatus,
)

PENDING_QUOTES = (QuoteStatus.RASCUNHO, QuoteStatus.ENVIADO)
CLOSED_ORDERS = (OrderStatus.CONCLUIDA, OrderStatus.ENTREGUE, OrderStatus.CANCELADA)
OPEN_TASKS = (TaskStatus.PENDENTE, TaskStatus.EM_CURSO, TaskStatus.PAUSADA)
MONEY = DecimalField(max_digits=14, decimal_places=2)
ZERO = Value(Decimal("0"), output_field=MONEY)


def _stat(key, label, value, *, kind="count", tone="neutral", hint=""):
    return {
        "key": key,
        "label": label,
        "value": Decimal(value or 0),
        "kind": kind,
        "tone": tone,
        "hint": hint,
    }


def _bounds() -> tuple[datetime, datetime]:
    """Início de hoje e início do mês (hora local da oficina)."""
    today = timezone.localdate()
    tz = timezone.get_current_timezone()
    start_day = timezone.make_aware(datetime.combine(today, time.min), tz)
    start_month = timezone.make_aware(
        datetime.combine(date(today.year, today.month, 1), time.min), tz
    )
    return start_day, start_month


def _count(condition: Q | None = None, *, distinct: bool = False) -> Count:
    return Count("id", filter=condition, distinct=distinct)


def _order_stats(queryset, start_day, start_month, *, distinct=False) -> dict:
    """Todos os números de OS numa só consulta."""
    delivered = Q(status=OrderStatus.ENTREGUE)
    return queryset.aggregate(
        pending=_count(~Q(status__in=CLOSED_ORDERS), distinct=distinct),
        ready=_count(Q(status=OrderStatus.CONCLUIDA), distinct=distinct),
        delivered_today=_count(delivered & Q(delivered_at__gte=start_day), distinct=distinct),
        delivered_month=_count(delivered & Q(delivered_at__gte=start_month), distinct=distinct),
        completed_month=_count(Q(completed_at__gte=start_month), distinct=distinct),
        total_today=Coalesce(Sum("total", filter=delivered & Q(delivered_at__gte=start_day)), ZERO),
        total_month=Coalesce(
            Sum("total", filter=delivered & Q(delivered_at__gte=start_month)), ZERO
        ),
    )


def _quote_stats(queryset, start_month, *, distinct=False) -> dict:
    """Todos os números de orçamentos numa só consulta."""
    this_month = Q(decided_at__gte=start_month)
    return queryset.aggregate(
        pending=_count(Q(status__in=PENDING_QUOTES), distinct=distinct),
        approved=_count(Q(status=QuoteStatus.APROVADO) & this_month, distinct=distinct),
        rejected=_count(Q(status=QuoteStatus.REJEITADO) & this_month, distinct=distinct),
    )


def _people_counts() -> dict:
    return {
        "customers": Customer.objects.filter(is_active=True).count(),
        "mechanics": Mechanic.objects.filter(is_active=True).count(),
    }


def admin_panel() -> dict:
    start_day, start_month = _bounds()
    orders = _order_stats(ServiceOrder.objects.order_by(), start_day, start_month)
    quotes = _quote_stats(Quote.objects.order_by(), start_month)
    parts = (
        Part.objects.filter(is_active=True)
        .order_by()
        .aggregate(
            total=Count("id"),
            low=Count("id", filter=Q(min_stock__gt=0, quantity__lte=F("min_stock"))),
        )
    )
    people = _people_counts()
    return {
        "panel": "admin",
        "title": "Painel do administrador",
        "stats": [
            _stat(
                "delivered_today_total",
                "Entregue hoje",
                orders["total_today"],
                kind="money",
                tone="success",
                hint="Valor das OS entregues hoje",
            ),
            _stat(
                "delivered_month_total",
                "Entregue no mês",
                orders["total_month"],
                kind="money",
                tone="info",
                hint="Valor das OS entregues este mês",
            ),
            _stat("quotes_pending", "Orçamentos pendentes", quotes["pending"], tone="warning"),
            _stat(
                "quotes_approved",
                "Orçamentos aprovados",
                quotes["approved"],
                tone="success",
                hint="Aprovados este mês",
            ),
            _stat("orders_pending", "Serviços pendentes", orders["pending"], tone="danger"),
            _stat("orders_ready", "Prontos para entrega", orders["ready"], tone="info"),
            _stat("deliveries_month", "Entregas do mês", orders["delivered_month"], tone="success"),
            _stat("parts_total", "Produtos registados", parts["total"]),
            _stat(
                "low_stock",
                "Estoque baixo",
                parts["low"],
                tone="danger",
                hint="Produtos no mínimo ou abaixo",
            ),
            _stat("customers_total", "Total de clientes", people["customers"], tone="info"),
            _stat("mechanics_total", "Total de mecânicos", people["mechanics"], tone="info"),
        ],
    }


def reception_panel() -> dict:
    start_day, start_month = _bounds()
    orders = _order_stats(ServiceOrder.objects.order_by(), start_day, start_month)
    quotes = _quote_stats(Quote.objects.order_by(), start_month)
    customers = Customer.objects.filter(is_active=True).count()
    return {
        "panel": "reception",
        "title": "Painel da recepção",
        "stats": [
            _stat("quotes_pending", "Orçamentos pendentes", quotes["pending"], tone="warning"),
            _stat(
                "quotes_approved",
                "Orçamentos aprovados",
                quotes["approved"],
                tone="success",
                hint="Aprovados este mês",
            ),
            _stat(
                "quotes_rejected",
                "Orçamentos rejeitados",
                quotes["rejected"],
                tone="danger",
                hint="Rejeitados este mês",
            ),
            _stat("orders_pending", "Serviços pendentes", orders["pending"], tone="danger"),
            _stat(
                "orders_ready",
                "Prontos para entrega",
                orders["ready"],
                tone="info",
                hint="Concluídos à espera do cliente",
            ),
            _stat(
                "deliveries_today", "Entregas de hoje", orders["delivered_today"], tone="success"
            ),
            _stat("deliveries_month", "Entregas do mês", orders["delivered_month"], tone="success"),
            _stat("customers_total", "Total de clientes", customers, tone="info"),
        ],
    }


def mechanic_panel(user) -> dict:
    """Painel do mecânico. Só o Mecânico vê o seu trabalho; os restantes perfis com
    acesso (Direcção e Chefe de oficina) vêem o trabalho de todos os mecânicos."""
    start_day, start_month = _bounds()
    orders = ServiceOrder.objects.order_by()
    tasks = ServiceOrderTask.objects.order_by()
    quotes = Quote.objects.order_by()
    title = "Painel dos mecânicos"
    hint = ""
    distinct = False

    if user.role == "MECHANIC":
        mechanic = mechanic_for_user(user)
        title = "O meu painel"
        if mechanic is None:
            empty = {"pending": 0, "completed_month": 0}
            return _mechanic_payload(
                title, "Sem ficha de mecânico ligada a este utilizador", empty, 0, 0
            )
        # O JOIN com tarefas pode repetir a OS: contagens com DISTINCT.
        orders = orders.filter(Q(responsible=mechanic) | Q(tasks__mechanic=mechanic))
        distinct = True
        tasks = tasks.filter(mechanic=mechanic)
        my_order_ids = ServiceOrder.objects.filter(
            Q(responsible=mechanic) | Q(tasks__mechanic=mechanic)
        ).values("id")
        quotes = quotes.filter(
            Q(service_order__in=my_order_ids) | Q(diagnostic__performed_by=mechanic)
        )

    order_stats = _order_stats(orders, start_day, start_month, distinct=distinct)
    open_tasks = tasks.filter(status__in=OPEN_TASKS).count()
    pending_quotes = quotes.filter(status__in=PENDING_QUOTES).values("id").distinct().count()
    return _mechanic_payload(title, hint, order_stats, open_tasks, pending_quotes)


def _mechanic_payload(title, hint, orders, open_tasks, pending_quotes) -> dict:
    return {
        "panel": "mechanic",
        "title": title,
        "stats": [
            _stat(
                "orders_pending", "Serviços pendentes", orders["pending"], tone="danger", hint=hint
            ),
            _stat("tasks_open", "Tarefas por fazer", open_tasks, tone="warning", hint=hint),
            _stat(
                "orders_completed_month",
                "Serviços concluídos",
                orders["completed_month"],
                tone="success",
                hint="Concluídos este mês",
            ),
            _stat("quotes_pending", "Orçamentos pendentes", pending_quotes, tone="info", hint=hint),
        ],
    }
