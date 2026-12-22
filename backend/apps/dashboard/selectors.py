"""Indicadores dos painéis (Administrador, Recepção, Mecânico).

Eficiência: cada tabela é lida **uma única vez** por painel com agregação condicional
(`COUNT(...) FILTER (WHERE ...)` / `SUM(...) FILTER (...)`), em vez de uma consulta por
cartão. Os gráficos acrescentam no máximo três consultas agrupadas por painel.

Só usa dados que existem na Etapa 1 (orçamentos, OS, estoque, clientes, mecânicos).
Os cartões financeiros (entradas, saídas, saldo, comissões) chegam na Etapa 2.
"""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal

from django.db.models import Count, DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncMonth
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
from apps.vehicles.models import Vehicle

PENDING_QUOTES = (QuoteStatus.RASCUNHO, QuoteStatus.ENVIADO)
CLOSED_ORDERS = (OrderStatus.CONCLUIDA, OrderStatus.ENTREGUE, OrderStatus.CANCELADA)
MONTH_LABELS = (
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
)
OPEN_TASKS = (TaskStatus.PENDENTE, TaskStatus.EM_CURSO, TaskStatus.PAUSADA)
MONEY = DecimalField(max_digits=14, decimal_places=2)
CHART_MONTHS = 6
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
    received = ~Q(status=OrderStatus.CANCELADA)
    return queryset.aggregate(
        received_total=_count(received, distinct=distinct),
        received_today=_count(received & Q(received_at__gte=start_day), distinct=distinct),
        received_month=_count(received & Q(received_at__gte=start_month), distinct=distinct),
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


def _chart_months() -> tuple[list[date], datetime]:
    """Primeiro dia dos últimos meses (o actual incluído) e início do período."""
    today = timezone.localdate()
    index = today.year * 12 + today.month - 1
    months = [
        date((index - back) // 12, (index - back) % 12 + 1, 1)
        for back in range(CHART_MONTHS - 1, -1, -1)
    ]
    start = timezone.make_aware(
        datetime.combine(months[0], time.min), timezone.get_current_timezone()
    )
    return months, start


def _by_month(queryset, field: str, **aggregates) -> dict[date, dict]:
    rows = (
        queryset.order_by()
        .annotate(month=TruncMonth(field))
        .values("month")
        .annotate(**aggregates)
        .values("month", *aggregates)
    )
    return {timezone.localtime(row["month"]).date(): row for row in rows}


def _month_chart(key, title, months, rows, series, *, kind="count") -> dict:
    """Gráfico de colunas mensal; os meses sem registos ficam a zero."""
    return {
        "key": key,
        "title": title,
        "type": "columns",
        "kind": kind,
        "series": [{"key": name, "label": label} for name, label in series],
        "points": [
            {
                "key": month.isoformat(),
                "label": f"{MONTH_LABELS[month.month - 1]} {month.year}",
                "values": [Decimal(rows.get(month, {}).get(name) or 0) for name, _ in series],
            }
            for month in months
        ],
    }


def _deliveries_by_month(start) -> dict[date, dict]:
    return _by_month(
        ServiceOrder.objects.filter(status=OrderStatus.ENTREGUE, delivered_at__gte=start),
        "delivered_at",
        deliveries=Count("id"),
        amount=Coalesce(Sum("total"), ZERO),
    )


def _deliveries_chart(months, rows) -> dict:
    return _month_chart(
        "deliveries_by_month", "Entregas por mês", months, rows, [("deliveries", "Entregas")]
    )


def _quotes_chart(months, start) -> dict:
    rows = _by_month(
        Quote.objects.filter(decided_at__gte=start),
        "decided_at",
        approved=_count(Q(status=QuoteStatus.APROVADO)),
        rejected=_count(Q(status=QuoteStatus.REJEITADO)),
    )
    return _month_chart(
        "quotes_by_month",
        "Orçamentos decididos por mês",
        months,
        rows,
        [("approved", "Aprovados"), ("rejected", "Rejeitados")],
    )


def _status_chart(queryset) -> dict:
    """OS ainda na oficina, por estado e pela ordem do processo."""
    counts = dict(
        queryset.exclude(status__in=(OrderStatus.ENTREGUE, OrderStatus.CANCELADA))
        .order_by()
        .values_list("status")
        .annotate(total=Count("id"))
    )
    return {
        "key": "orders_by_status",
        "title": "Serviços na oficina por estado",
        "type": "bars",
        "kind": "count",
        "series": [{"key": "orders", "label": "Ordens de serviço"}],
        "points": [
            {"key": status.value, "label": status.label, "values": [Decimal(counts[status.value])]}
            for status in OrderStatus
            if counts.get(status.value)
        ],
    }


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
    months, start = _chart_months()
    deliveries = _deliveries_by_month(start)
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
            _stat("orders_pending", "Serviços pendentes", orders["pending"], tone="info"),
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
        "charts": [
            _month_chart(
                "delivered_total_by_month",
                "Valor entregue por mês",
                months,
                deliveries,
                [("amount", "Valor entregue")],
                kind="money",
            ),
            _status_chart(ServiceOrder.objects.all()),
            _quotes_chart(months, start),
            _deliveries_chart(months, deliveries),
        ],
    }


def _services_chart(months, start) -> dict:
    """Atendimentos (OS abertas, sem as canceladas) e entregas, lado a lado."""
    received = _by_month(
        ServiceOrder.objects.filter(received_at__gte=start).exclude(status=OrderStatus.CANCELADA),
        "received_at",
        received=Count("id"),
    )
    delivered = _deliveries_by_month(start)
    rows = {month: {**received.get(month, {}), **delivered.get(month, {})} for month in months}
    return _month_chart(
        "services_by_month",
        "Atendimentos e entregas por mês",
        months,
        rows,
        [("received", "Atendimentos"), ("deliveries", "Entregas")],
    )


def reception_panel() -> dict:
    """Dia-a-dia da recepção: quatro cartões, com os números secundários na legenda.

    Um atendimento é uma OS aberta; as canceladas não contam."""
    start_day, start_month = _bounds()
    orders = _order_stats(ServiceOrder.objects.order_by(), start_day, start_month)
    quotes = _quote_stats(Quote.objects.order_by(), start_month)
    customers = Customer.objects.order_by().aggregate(
        total=_count(Q(is_active=True)),
        new=_count(Q(is_active=True, created_at__gte=start_month)),
    )
    vehicles = Vehicle.objects.filter(is_active=True).count()
    months, start = _chart_months()
    return {
        "panel": "reception",
        "title": "Painel da recepção",
        "stats": [
            _stat(
                "services_today",
                "Atendimentos de hoje",
                orders["received_today"],
                tone="info",
                hint=f"Este mês: {orders['received_month']} · Total: {orders['received_total']}",
            ),
            _stat(
                "orders_pending",
                "Serviços pendentes",
                orders["pending"],
                tone="info",
                hint=(
                    f"Prontos para entrega: {orders['ready']} · "
                    f"Entregues hoje: {orders['delivered_today']}"
                ),
            ),
            _stat(
                "quotes_pending",
                "Orçamentos pendentes",
                quotes["pending"],
                tone="warning",
                hint=(
                    f"Este mês: aprovados {quotes['approved']} · rejeitados {quotes['rejected']}"
                ),
            ),
            _stat(
                "customers_total",
                "Total de clientes",
                customers["total"],
                tone="info",
                hint=f"Novos este mês: {customers['new']} · Veículos: {vehicles}",
            ),
        ],
        "charts": [
            _services_chart(months, start),
            _status_chart(ServiceOrder.objects.all()),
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
    # Sem JOIN com tarefas: as contagens agrupadas dos gráficos não repetem OS.
    chart_orders = ServiceOrder.objects.all()

    if user.role == "MECHANIC":
        mechanic = mechanic_for_user(user)
        title = "O meu painel"
        if mechanic is None:
            empty = {"pending": 0, "completed_month": 0}
            return _mechanic_payload(
                title, "Sem ficha de mecânico ligada a este utilizador", empty, 0, 0, []
            )
        # O JOIN com tarefas pode repetir a OS: contagens com DISTINCT.
        orders = orders.filter(Q(responsible=mechanic) | Q(tasks__mechanic=mechanic))
        distinct = True
        tasks = tasks.filter(mechanic=mechanic)
        my_order_ids = ServiceOrder.objects.filter(
            Q(responsible=mechanic) | Q(tasks__mechanic=mechanic)
        ).values("id")
        chart_orders = chart_orders.filter(id__in=my_order_ids)
        quotes = quotes.filter(
            Q(service_order__in=my_order_ids) | Q(diagnostic__performed_by=mechanic)
        )

    order_stats = _order_stats(orders, start_day, start_month, distinct=distinct)
    open_tasks = tasks.filter(status__in=OPEN_TASKS).count()
    pending_quotes = quotes.filter(status__in=PENDING_QUOTES).values("id").distinct().count()
    months, start = _chart_months()
    completed = _by_month(
        chart_orders.filter(completed_at__gte=start), "completed_at", completed=Count("id")
    )
    charts = [
        _status_chart(chart_orders),
        _month_chart(
            "completed_by_month",
            "Serviços concluídos por mês",
            months,
            completed,
            [("completed", "Concluídos")],
        ),
    ]
    return _mechanic_payload(title, hint, order_stats, open_tasks, pending_quotes, charts)


def _mechanic_payload(title, hint, orders, open_tasks, pending_quotes, charts) -> dict:
    return {
        "panel": "mechanic",
        "title": title,
        "stats": [
            _stat(
                "orders_pending", "Serviços pendentes", orders["pending"], tone="info", hint=hint
            ),
            _stat("tasks_open", "Tarefas por fazer", open_tasks, tone="warning", hint=hint),
            _stat(
                "orders_completed_month",
                "Serviços concluídos",
                orders["completed_month"],
                tone="success",
                hint="Concluídos este mês",
            ),
            _stat(
                "quotes_pending", "Orçamentos pendentes", pending_quotes, tone="warning", hint=hint
            ),
        ],
        "charts": charts,
    }
