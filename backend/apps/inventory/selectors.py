"""Consultas de inventário."""

from decimal import Decimal

from django.db.models import Case, DecimalField, F, Q, QuerySet, Sum, Value, When
from django.db.models.functions import Coalesce

from .models import INBOUND, Part, StockMovement

QTY = DecimalField(max_digits=12, decimal_places=3)


def low_stock_parts(queryset: QuerySet[Part] | None = None) -> QuerySet[Part]:
    """Peças activas no mínimo ou abaixo dele (RF-INV-06). Mínimo zero = sem alerta."""
    queryset = Part.objects.all() if queryset is None else queryset
    return queryset.filter(is_active=True, min_stock__gt=0, quantity__lte=F("min_stock"))


def movements() -> QuerySet[StockMovement]:
    return StockMovement.objects.select_related("part", "created_by")


def movements_balance(part_id) -> Decimal:
    """Soma com sinal dos movimentos — tem de igualar `Part.quantity` (ADR-0012)."""
    signed = Case(
        When(movement_type__in=list(INBOUND), then=F("quantity")),
        default=-F("quantity"),
        output_field=QTY,
    )
    return StockMovement.objects.filter(part_id=part_id).aggregate(
        total=Coalesce(Sum(signed), Value(Decimal("0"), output_field=QTY))
    )["total"]


def part_search(term: str) -> Q:
    """Nome e marca por fragmento; códigos (SKU, referência) pelo início."""
    term = term.strip()
    return (
        Q(name__icontains=term)
        | Q(sku__istartswith=term)
        | Q(manufacturer_ref__istartswith=term)
        | Q(brand__icontains=term)
    )
