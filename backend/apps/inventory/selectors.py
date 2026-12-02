"""Consultas de inventário com âmbito de oficina."""

from decimal import Decimal

from django.db.models import Case, DecimalField, F, Q, QuerySet, Sum, Value, When
from django.db.models.functions import Coalesce

from apps.accounts.models import Membership
from apps.tenants.models import Tenant
from apps.workshops.selectors import accessible_workshop_ids

from .models import INBOUND, StockLevel, StockMovement

QTY = DecimalField(max_digits=12, decimal_places=3)


def levels_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[StockLevel]:
    return StockLevel.objects.filter(
        tenant=tenant,
        workshop_id__in=accessible_workshop_ids(tenant=tenant, membership=membership),
    ).select_related("part", "workshop")


def with_effective_min(queryset: QuerySet[StockLevel]) -> QuerySet[StockLevel]:
    """Mínimo da oficina, ou o mínimo padrão da peça."""
    return queryset.annotate(
        effective_min=Coalesce("min_stock", "part__min_stock", output_field=QTY)
    )


def low_stock(queryset: QuerySet[StockLevel]) -> QuerySet[StockLevel]:
    """Abaixo do mínimo (RF-INV-06). Mínimo zero = sem alerta."""
    return with_effective_min(queryset).filter(
        effective_min__gt=0, quantity__lt=F("effective_min"), part__is_active=True
    )


def movements_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[StockMovement]:
    return StockMovement.objects.filter(
        tenant=tenant,
        workshop_id__in=accessible_workshop_ids(tenant=tenant, membership=membership),
    ).select_related("part", "workshop", "created_by")


def movements_balance(part_id, workshop_id) -> Decimal:
    """Soma com sinal dos movimentos — tem de igualar StockLevel.quantity (ADR-0012)."""
    signed = Case(
        When(movement_type__in=list(INBOUND), then=F("quantity")),
        default=-F("quantity"),
        output_field=QTY,
    )
    total = StockMovement.objects.filter(part_id=part_id, workshop_id=workshop_id).aggregate(
        total=Coalesce(Sum(signed), Value(Decimal("0"), output_field=QTY))
    )["total"]
    return total


def part_search(term: str) -> Q:
    term = term.strip()
    return (
        Q(name__icontains=term)
        | Q(sku__icontains=term)
        | Q(manufacturer_ref__icontains=term)
        | Q(brand__icontains=term)
    )
