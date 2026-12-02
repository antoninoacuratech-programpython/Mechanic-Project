"""Regras do inventário (RF-INV; ADR-0012).

Todo o stock muda por `_apply_movement`, que numa só transacção:
1. bloqueia a linha de stock da peça na oficina (`select_for_update`);
2. recusa stock negativo, salvo configuração da empresa (RF-INV-05);
3. recalcula o custo médio ponderado nas entradas (RF-INV-08);
4. grava o movimento imutável e actualiza a cache `StockLevel.quantity`.
"""

import uuid
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers

from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.money import money
from apps.tenants.models import Tenant
from apps.workshops.models import Workshop

from .models import (
    INBOUND,
    CountStatus,
    MovementType,
    Part,
    PartCategory,
    ReferenceType,
    StockCount,
    StockCountLine,
    StockLevel,
    StockMovement,
    Tool,
)

ZERO_QTY = Decimal("0.000")


def _field_error(field: str, message: str) -> serializers.ValidationError:
    return serializers.ValidationError({field: [message]})


# --- Catálogo de peças e ferramentas (RF-INV-01, 09) ----------------------------------


def save_category(*, tenant: Tenant, name: str, category: PartCategory | None = None):
    category = category or PartCategory(tenant=tenant)
    category.name = name.strip()
    try:
        with transaction.atomic():
            category.save()
    except IntegrityError as exc:
        raise DomainError("Já existe uma categoria com este nome.", code="CATEGORY_EXISTS") from exc
    return category


_PART_FIELDS = (
    "category",
    "sku",
    "manufacturer_ref",
    "name",
    "brand",
    "unit",
    "sale_price",
    "min_stock",
    "is_active",
)


def save_part(*, tenant: Tenant, part: Part | None = None, request=None, **data) -> Part:
    """O custo médio não é editável: resulta das entradas de stock (RF-INV-08)."""
    creating = part is None
    part = part or Part(tenant=tenant)
    for key, value in data.items():
        if key in _PART_FIELDS:
            setattr(part, key, value.strip() if isinstance(value, str) else value)
    if "sku" in data:
        part.sku = part.sku.upper()
    try:
        with transaction.atomic():
            part.save()
    except IntegrityError as exc:
        raise DomainError(
            "Já existe uma peça com este código (SKU).", code="PART_SKU_EXISTS"
        ) from exc
    audit(
        "part.created" if creating else "part.changed", request=request, tenant=tenant, entity=part
    )
    return part


def save_tool(*, tenant: Tenant, tool: Tool | None = None, request=None, **data) -> Tool:
    tool = tool or Tool(tenant=tenant)
    for key in ("workshop", "code", "name", "condition", "location", "notes"):
        if key in data:
            value = data[key]
            setattr(tool, key, value.strip() if isinstance(value, str) else value)
    tool.code = tool.code.upper()
    try:
        with transaction.atomic():
            tool.save()
    except IntegrityError as exc:
        raise DomainError(
            "Já existe uma ferramenta com este código.", code="TOOL_CODE_EXISTS"
        ) from exc
    audit("tool.saved", request=request, tenant=tenant, entity=tool)
    return tool


# --- Motor de movimentos (ADR-0012) -------------------------------------------------


def _locked_level(part: Part, workshop: Workshop) -> StockLevel:
    level, _ = StockLevel.objects.get_or_create(
        tenant=part.tenant, part=part, workshop=workshop, defaults={"quantity": ZERO_QTY}
    )
    return StockLevel.objects.select_for_update().get(pk=level.pk)


def _apply_movement(
    *,
    part: Part,
    workshop: Workshop,
    movement_type: str,
    quantity: Decimal,
    unit_cost: Decimal | None = None,
    reference_type: str = ReferenceType.MANUAL,
    reference_id=None,
    transfer_group_id=None,
    reversed_movement: StockMovement | None = None,
    reason: str = "",
    actor=None,
) -> StockMovement:
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Movimentos de stock exigem uma transacção.")
    quantity = Decimal(quantity)
    if quantity <= 0:
        raise _field_error("quantity", "A quantidade tem de ser positiva.")
    if workshop.tenant_id != part.tenant_id:
        raise _field_error("workshop", "Registo não encontrado.")
    inbound = movement_type in INBOUND
    level = _locked_level(part, workshop)
    new_quantity = level.quantity + quantity if inbound else level.quantity - quantity
    if new_quantity < 0 and not part.tenant.settings.allow_negative_stock:
        raise DomainError(
            f"Stock insuficiente de {part.name} em {workshop.name}: "
            f"disponível {level.quantity.normalize():f}, pedido {quantity.normalize():f}.",
            code="INSUFFICIENT_STOCK",
            details={"available": str(level.quantity), "requested": str(quantity)},
        )

    locked_part = Part.objects.select_for_update().get(pk=part.pk)
    if movement_type == MovementType.ENTRADA:
        # Custo médio ponderado sobre o stock total da empresa (RF-INV-08).
        cost = money(unit_cost if unit_cost is not None else locked_part.average_cost)
        total = (
            StockLevel.objects.filter(part=locked_part).aggregate(t=Sum("quantity"))["t"]
            or ZERO_QTY
        )
        if total <= 0:
            locked_part.average_cost = cost
        else:
            locked_part.average_cost = money(
                (total * locked_part.average_cost + quantity * cost) / (total + quantity)
            )
        locked_part.save(update_fields=["average_cost", "updated_at"])
    else:
        cost = money(unit_cost if unit_cost is not None else locked_part.average_cost)

    level.quantity = new_quantity
    level.save(update_fields=["quantity", "updated_at"])
    movement = StockMovement.objects.create(
        tenant=part.tenant,
        workshop=workshop,
        part=part,
        movement_type=movement_type,
        quantity=quantity,
        unit_cost=cost,
        balance_after=new_quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        transfer_group_id=transfer_group_id,
        reversed_movement=reversed_movement,
        reason=reason.strip(),
        created_by=actor,
    )
    return movement


@transaction.atomic
def receive_stock(
    *,
    part,
    workshop,
    quantity,
    unit_cost,
    reason="",
    actor=None,
    request=None,
    reference_type=ReferenceType.MANUAL,
    reference_id=None,
) -> StockMovement:
    """Entrada (compra ou stock inicial). Actualiza o custo médio."""
    movement = _apply_movement(
        part=part,
        workshop=workshop,
        movement_type=MovementType.ENTRADA,
        quantity=quantity,
        unit_cost=unit_cost,
        reference_type=reference_type,
        reference_id=reference_id,
        reason=reason,
        actor=actor,
    )
    audit("stock.received", request=request, tenant=part.tenant, entity=movement)
    return movement


@transaction.atomic
def adjust_stock(*, part, workshop, delta: Decimal, reason: str, actor=None, request=None):
    """Ajuste manual (+/−) com motivo obrigatório (RF-INV-03)."""
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo do ajuste.")
    delta = Decimal(delta)
    if delta == 0:
        raise _field_error("delta", "O ajuste não pode ser zero.")
    movement = _apply_movement(
        part=part,
        workshop=workshop,
        movement_type=MovementType.AJUSTE_POS if delta > 0 else MovementType.AJUSTE_NEG,
        quantity=abs(delta),
        reason=reason,
        actor=actor,
    )
    audit(
        "stock.adjusted",
        request=request,
        tenant=part.tenant,
        entity=movement,
        changes={"delta": str(delta), "reason": reason.strip()},
    )
    return movement


@transaction.atomic
def transfer_stock(*, part, source, target, quantity, reason="", actor=None, request=None):
    """Transferência entre oficinas: dois movimentos ligados (ADR-0012)."""
    if source.id == target.id:
        raise _field_error("target", "Escolha uma oficina diferente.")
    group = uuid.uuid4()
    out = _apply_movement(
        part=part,
        workshop=source,
        movement_type=MovementType.TRANSF_SAIDA,
        quantity=quantity,
        reference_type=ReferenceType.TRANSFER,
        transfer_group_id=group,
        reason=reason,
        actor=actor,
    )
    inbound = _apply_movement(
        part=part,
        workshop=target,
        movement_type=MovementType.TRANSF_ENTRADA,
        quantity=quantity,
        unit_cost=out.unit_cost,
        reference_type=ReferenceType.TRANSFER,
        transfer_group_id=group,
        reason=reason,
        actor=actor,
    )
    audit(
        "stock.transferred",
        request=request,
        tenant=part.tenant,
        entity=out,
        changes={"to": str(target.id), "quantity": str(quantity)},
    )
    return out, inbound


def issue_stock(*, part, workshop, quantity, reference_id, actor=None) -> StockMovement:
    """Saída para uma linha de OS (RF-SOR-10), dentro da transacção do módulo de OS."""
    return _apply_movement(
        part=part,
        workshop=workshop,
        movement_type=MovementType.SAIDA,
        quantity=quantity,
        reference_type=ReferenceType.SERVICE_ORDER_ITEM,
        reference_id=reference_id,
        actor=actor,
    )


def return_stock(*, part, workshop, quantity, unit_cost, reference_id, reason="", actor=None):
    """Devolução de peças não aplicadas (ex.: OS cancelada)."""
    return _apply_movement(
        part=part,
        workshop=workshop,
        movement_type=MovementType.DEVOLUCAO,
        quantity=quantity,
        unit_cost=unit_cost,
        reference_type=ReferenceType.SERVICE_ORDER_ITEM,
        reference_id=reference_id,
        reason=reason,
        actor=actor,
    )


_INVERSE = {
    MovementType.ENTRADA: MovementType.AJUSTE_NEG,
    MovementType.AJUSTE_POS: MovementType.AJUSTE_NEG,
    MovementType.AJUSTE_NEG: MovementType.AJUSTE_POS,
    MovementType.SAIDA: MovementType.DEVOLUCAO,
    MovementType.DEVOLUCAO: MovementType.AJUSTE_NEG,
}


@transaction.atomic
def reverse_movement(*, movement: StockMovement, reason: str, actor=None, request=None):
    """Correcção por movimento inverso (RF-INV-04). Transferências corrigem-se com outra
    transferência; movimentos de OS, na própria OS."""
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo da correcção.")
    if movement.reference_type in (ReferenceType.TRANSFER, ReferenceType.SERVICE_ORDER_ITEM):
        raise DomainError(
            "Este movimento corrige-se na origem (transferência inversa ou na OS).",
            code="MOVEMENT_NOT_REVERSIBLE",
        )
    if hasattr(movement, "reversal") or movement.reference_type == ReferenceType.REVERSAL:
        raise DomainError("Este movimento já foi corrigido.", code="MOVEMENT_ALREADY_REVERSED")
    inverse = _apply_movement(
        part=movement.part,
        workshop=movement.workshop,
        movement_type=_INVERSE[movement.movement_type],
        quantity=movement.quantity,
        unit_cost=movement.unit_cost,
        reference_type=ReferenceType.REVERSAL,
        reference_id=movement.id,
        reversed_movement=movement,
        reason=reason,
        actor=actor,
    )
    audit(
        "stock.reversed",
        request=request,
        tenant=movement.tenant,
        entity=inverse,
        changes={"original": str(movement.id), "reason": reason.strip()},
    )
    return inverse


# --- Contagens (RF-INV-10) -----------------------------------------------------------


@transaction.atomic
def open_count(*, workshop: Workshop, notes="", actor=None, request=None) -> StockCount:
    if StockCount.objects.filter(workshop=workshop, status=CountStatus.ABERTA).exists():
        raise DomainError("Já existe uma contagem aberta nesta oficina.", code="COUNT_ALREADY_OPEN")
    count = StockCount.objects.create(
        tenant=workshop.tenant, workshop=workshop, notes=notes.strip(), created_by=actor
    )
    levels = {lvl.part_id: lvl.quantity for lvl in StockLevel.objects.filter(workshop=workshop)}
    parts = Part.objects.filter(tenant=workshop.tenant, is_active=True)
    StockCountLine.objects.bulk_create(
        [
            StockCountLine(
                tenant=workshop.tenant,
                count=count,
                part=part,
                expected_quantity=levels.get(part.id, ZERO_QTY),
            )
            for part in parts
        ]
    )
    audit("stock_count.opened", request=request, tenant=workshop.tenant, entity=count)
    return count


def record_counts(*, count: StockCount, values: list[dict]) -> None:
    if count.status != CountStatus.ABERTA:
        raise DomainError("A contagem está fechada.", code="COUNT_CLOSED")
    lines = {line.part_id: line for line in count.lines.all()}
    for item in values:
        line = lines.get(item["part"].id)
        if line is None:
            raise _field_error("lines", "Peça fora desta contagem.")
        line.counted_quantity = item["counted_quantity"]
        line.save(update_fields=["counted_quantity", "updated_at"])


@transaction.atomic
def close_count(*, count: StockCount, actor=None, request=None) -> StockCount:
    """Gera ajustes para que o stock fique igual ao contado.

    A diferença é calculada face ao stock no momento do fecho (inclui movimentos
    feitos durante a contagem). Linhas não contadas não geram ajuste.
    """
    count = StockCount.objects.select_for_update().get(pk=count.pk)
    if count.status != CountStatus.ABERTA:
        raise DomainError("A contagem já está fechada.", code="COUNT_CLOSED")
    adjusted = 0
    for line in count.lines.select_related("part").filter(counted_quantity__isnull=False):
        level = _locked_level(line.part, count.workshop)
        delta = line.counted_quantity - level.quantity
        if delta == 0:
            continue
        line.adjustment = _apply_movement(
            part=line.part,
            workshop=count.workshop,
            movement_type=MovementType.AJUSTE_POS if delta > 0 else MovementType.AJUSTE_NEG,
            quantity=abs(delta),
            reference_type=ReferenceType.STOCK_COUNT,
            reference_id=count.id,
            reason="Contagem de inventário",
            actor=actor,
        )
        line.save(update_fields=["adjustment", "updated_at"])
        adjusted += 1
    count.status = CountStatus.FECHADA
    count.closed_at = timezone.now()
    count.save(update_fields=["status", "closed_at", "updated_at"])
    audit(
        "stock_count.closed",
        request=request,
        tenant=count.tenant,
        entity=count,
        changes={"adjustments": adjusted},
    )
    return count


def set_level_settings(*, part: Part, workshop: Workshop, request=None, **data) -> StockLevel:
    """Mínimo por oficina (vazio = usa o da peça) e localização na prateleira."""
    level, _ = StockLevel.objects.get_or_create(
        tenant=part.tenant, part=part, workshop=workshop, defaults={"quantity": ZERO_QTY}
    )
    if "min_stock" in data:
        level.min_stock = data["min_stock"]
    if "location" in data:
        level.location = (data["location"] or "").strip()
    level.save()
    return level
