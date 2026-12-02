"""Regras do inventário (RF-INV; ADR-0012).

Todo o stock muda por `_apply_movement`, que numa só transacção:
1. bloqueia a linha da peça (`select_for_update`);
2. recusa stock negativo, salvo configuração da oficina (RF-INV-05);
3. recalcula o custo médio ponderado nas entradas (RF-INV-08);
4. grava o movimento imutável e actualiza a cache `Part.quantity`.

Operações com muitas linhas (contagens, peças de uma OS) bloqueiam as peças de uma
vez com `lock_parts` e gravam com `_apply_movements` (mesmas regras, em bloco).
"""

from collections.abc import Callable
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.models import Oficina
from apps.core.money import money

from .models import (
    INBOUND,
    CountStatus,
    MovementType,
    Part,
    PartCategory,
    ReferenceType,
    StockCount,
    StockCountLine,
    StockMovement,
    Tool,
)

ZERO_QTY = Decimal("0.000")


def _field_error(field: str, message: str) -> serializers.ValidationError:
    return serializers.ValidationError({field: [message]})


# --- Catálogo de peças e ferramentas (RF-INV-01, 09) ----------------------------------


def save_category(*, name: str, category: PartCategory | None = None):
    category = category or PartCategory()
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
    "location",
    "is_active",
)


def save_part(*, part: Part | None = None, request=None, **data) -> Part:
    """O stock e o custo médio não são editáveis: resultam dos movimentos (RF-INV-08)."""
    creating = part is None
    part = part or Part()
    changed = []
    for key, value in data.items():
        if key in _PART_FIELDS:
            setattr(part, key, value.strip() if isinstance(value, str) else value)
            changed.append(key)
    if "sku" in data:
        part.sku = part.sku.upper()
    try:
        with transaction.atomic():
            if creating:
                part.save()
            else:
                # Só os campos editados: nunca sobrepor `quantity`/`average_cost`,
                # que o motor de movimentos pode ter alterado entretanto.
                part.save(update_fields=[*changed, "updated_at"])
    except IntegrityError as exc:
        raise DomainError(
            "Já existe uma peça com este código (SKU).", code="PART_SKU_EXISTS"
        ) from exc
    audit("part.created" if creating else "part.changed", request=request, entity=part)
    return part


def save_tool(*, tool: Tool | None = None, request=None, **data) -> Tool:
    tool = tool or Tool()
    for key in ("code", "name", "condition", "location", "notes"):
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
    audit("tool.saved", request=request, entity=tool)
    return tool


# --- Motor de movimentos (ADR-0012) -------------------------------------------------


def _locked_part(part: Part) -> Part:
    return Part.objects.select_for_update().get(pk=part.pk)


def lock_parts(part_ids) -> dict:
    """Bloqueia várias peças numa só consulta, sempre pela mesma ordem (pk).

    A ordem fixa evita deadlocks entre transacções que movimentam as mesmas peças.
    """
    ids = sorted(set(part_ids), key=str)
    if not ids:
        return {}
    return Part.objects.select_for_update().order_by("pk").in_bulk(ids)


def _prepare_movement(
    *,
    part: Part,
    movement_type: str,
    quantity: Decimal,
    unit_cost: Decimal | None = None,
    reference_type: str = ReferenceType.MANUAL,
    reference_id=None,
    reversed_movement: StockMovement | None = None,
    reason: str = "",
    actor=None,
    locked: bool = False,
    allow_negative: bool | Callable[[], bool] | None = None,
) -> tuple[Part, StockMovement]:
    """Valida e calcula um movimento; altera a peça bloqueada em memória e devolve-a
    com o movimento por gravar. Quem chama grava ambos (`_apply_movement` ou em bloco).

    - `locked=True`: `part` já foi bloqueada por quem chama (ex.: `lock_parts`);
    - `allow_negative`: `Oficina.allow_negative_stock` já lido, ou função que o devolve
      (só chamada se o saldo ficar negativo); None = ler da oficina se for preciso.
    """
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Movimentos de stock exigem uma transacção.")
    quantity = Decimal(quantity)
    if quantity <= 0:
        raise _field_error("quantity", "A quantidade tem de ser positiva.")
    inbound = movement_type in INBOUND
    locked_part = part if locked else _locked_part(part)
    current = locked_part.quantity
    new_quantity = current + quantity if inbound else current - quantity
    if new_quantity < 0:
        if allow_negative is None:
            allow_negative = Oficina.get().allow_negative_stock
        elif callable(allow_negative):
            allow_negative = allow_negative()
        if not allow_negative:
            raise DomainError(
                f"Stock insuficiente de {locked_part.name}: "
                f"disponível {current.normalize():f}, pedido {quantity.normalize():f}.",
                code="INSUFFICIENT_STOCK",
                details={"available": str(current), "requested": str(quantity)},
            )

    cost = money(unit_cost if unit_cost is not None else locked_part.average_cost)
    if movement_type == MovementType.ENTRADA:
        # Custo médio ponderado sobre o stock existente (RF-INV-08).
        if current <= 0:
            locked_part.average_cost = cost
        else:
            locked_part.average_cost = money(
                (current * locked_part.average_cost + quantity * cost) / (current + quantity)
            )
    locked_part.quantity = new_quantity
    movement = StockMovement(
        part=locked_part,
        movement_type=movement_type,
        quantity=quantity,
        unit_cost=cost,
        balance_after=new_quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        reversed_movement=reversed_movement,
        reason=reason.strip(),
        created_by=actor,
    )
    return locked_part, movement


class MovementBatch:
    """Vários movimentos sobre peças JÁ bloqueadas (`lock_parts`), gravados em bloco.

    `add()` valida e calcula cada movimento de imediato (os erros surgem na mesma
    ordem que com `_apply_movement`); a mesma peça pode repetir-se e o saldo
    acumula. `save()` grava tudo com um UPDATE e um INSERT, qualquer que seja o
    número de linhas.
    """

    def __init__(self, *, allow_negative: bool | None = None):
        self._allow_negative = allow_negative
        self._parts: dict = {}
        self._movements: list[StockMovement] = []

    def allow_negative(self) -> bool:
        """`Oficina.allow_negative_stock`, lido no máximo uma vez (e só se preciso)."""
        if self._allow_negative is None:
            self._allow_negative = Oficina.get().allow_negative_stock
        return self._allow_negative

    def add(self, **spec) -> StockMovement:
        part, movement = _prepare_movement(**spec, locked=True, allow_negative=self.allow_negative)
        self._parts[part.pk] = part
        self._movements.append(movement)
        return movement

    def save(self) -> list[StockMovement]:
        if not self._movements:
            return []
        now = timezone.now()
        for part in self._parts.values():
            part.updated_at = now  # bulk_update não aplica auto_now
        Part.objects.bulk_update(
            list(self._parts.values()), ["quantity", "average_cost", "updated_at"]
        )
        return StockMovement.objects.bulk_create(self._movements)


def _apply_movement(
    *,
    part: Part,
    movement_type: str,
    quantity: Decimal,
    unit_cost: Decimal | None = None,
    reference_type: str = ReferenceType.MANUAL,
    reference_id=None,
    reversed_movement: StockMovement | None = None,
    reason: str = "",
    actor=None,
    locked: bool = False,
    allow_negative: bool | None = None,
) -> StockMovement:
    locked_part, movement = _prepare_movement(
        part=part,
        movement_type=movement_type,
        quantity=quantity,
        unit_cost=unit_cost,
        reference_type=reference_type,
        reference_id=reference_id,
        reversed_movement=reversed_movement,
        reason=reason,
        actor=actor,
        locked=locked,
        allow_negative=allow_negative,
    )
    locked_part.save(update_fields=["quantity", "average_cost", "updated_at"])
    # A instância de quem chamou fica coerente com a base de dados.
    part.quantity = locked_part.quantity
    part.average_cost = locked_part.average_cost
    movement.save()
    return movement


@transaction.atomic
def receive_stock(
    *,
    part,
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
        movement_type=MovementType.ENTRADA,
        quantity=quantity,
        unit_cost=unit_cost,
        reference_type=reference_type,
        reference_id=reference_id,
        reason=reason,
        actor=actor,
    )
    audit("stock.received", request=request, actor=actor, entity=movement)
    return movement


@transaction.atomic
def adjust_stock(*, part, delta: Decimal, reason: str, actor=None, request=None):
    """Ajuste manual (+/−) com motivo obrigatório (RF-INV-03)."""
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo do ajuste.")
    delta = Decimal(delta)
    if delta == 0:
        raise _field_error("delta", "O ajuste não pode ser zero.")
    movement = _apply_movement(
        part=part,
        movement_type=MovementType.AJUSTE_POS if delta > 0 else MovementType.AJUSTE_NEG,
        quantity=abs(delta),
        reason=reason,
        actor=actor,
    )
    audit(
        "stock.adjusted",
        request=request,
        actor=actor,
        entity=movement,
        changes={"delta": str(delta), "reason": reason.strip()},
    )
    return movement


def issue_stock(
    *, part, quantity, reference_id, actor=None, batch: MovementBatch | None = None
) -> StockMovement:
    """Saída para uma linha de OS (RF-SOR-10), dentro da transacção do módulo de OS.

    Com `batch`, `part` já está bloqueada e o movimento só é gravado em `batch.save()`.
    """
    spec = {
        "part": part,
        "movement_type": MovementType.SAIDA,
        "quantity": quantity,
        "reference_type": ReferenceType.SERVICE_ORDER_ITEM,
        "reference_id": reference_id,
        "actor": actor,
    }
    return batch.add(**spec) if batch is not None else _apply_movement(**spec)


def return_stock(
    *,
    part,
    quantity,
    unit_cost,
    reference_id,
    reason="",
    actor=None,
    batch: MovementBatch | None = None,
):
    """Devolução de peças não aplicadas (ex.: OS cancelada). `batch`: ver `issue_stock`."""
    spec = {
        "part": part,
        "movement_type": MovementType.DEVOLUCAO,
        "quantity": quantity,
        "unit_cost": unit_cost,
        "reference_type": ReferenceType.SERVICE_ORDER_ITEM,
        "reference_id": reference_id,
        "reason": reason,
        "actor": actor,
    }
    return batch.add(**spec) if batch is not None else _apply_movement(**spec)


_INVERSE = {
    MovementType.ENTRADA: MovementType.AJUSTE_NEG,
    MovementType.AJUSTE_POS: MovementType.AJUSTE_NEG,
    MovementType.AJUSTE_NEG: MovementType.AJUSTE_POS,
    MovementType.SAIDA: MovementType.DEVOLUCAO,
    MovementType.DEVOLUCAO: MovementType.AJUSTE_NEG,
}


@transaction.atomic
def reverse_movement(*, movement: StockMovement, reason: str, actor=None, request=None):
    """Correcção por movimento inverso (RF-INV-04). Movimentos de OS corrigem-se na
    própria OS."""
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo da correcção.")
    if movement.reference_type == ReferenceType.SERVICE_ORDER_ITEM:
        raise DomainError(
            "Este movimento corrige-se na origem (na OS).",
            code="MOVEMENT_NOT_REVERSIBLE",
        )
    if hasattr(movement, "reversal") or movement.reference_type == ReferenceType.REVERSAL:
        raise DomainError("Este movimento já foi corrigido.", code="MOVEMENT_ALREADY_REVERSED")
    inverse = _apply_movement(
        part=movement.part,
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
        actor=actor,
        entity=inverse,
        changes={"original": str(movement.id), "reason": reason.strip()},
    )
    return inverse


# --- Contagens (RF-INV-10) -----------------------------------------------------------


@transaction.atomic
def open_count(*, notes="", actor=None, request=None) -> StockCount:
    if StockCount.objects.filter(status=CountStatus.ABERTA).exists():
        raise DomainError("Já existe uma contagem aberta.", code="COUNT_ALREADY_OPEN")
    try:
        with transaction.atomic():
            count = StockCount.objects.create(notes=notes.strip(), created_by=actor)
    except IntegrityError as exc:  # corrida: outra contagem aberta em simultâneo
        raise DomainError("Já existe uma contagem aberta.", code="COUNT_ALREADY_OPEN") from exc
    StockCountLine.objects.bulk_create(
        [
            StockCountLine(count=count, part=part, expected_quantity=part.quantity)
            for part in Part.objects.filter(is_active=True)
        ]
    )
    audit("stock_count.opened", request=request, actor=actor, entity=count)
    return count


@transaction.atomic
def record_counts(*, count: StockCount, values: list[dict]) -> None:
    if count.status != CountStatus.ABERTA:
        raise DomainError("A contagem está fechada.", code="COUNT_CLOSED")
    lines = {line.part_id: line for line in StockCountLine.objects.filter(count=count)}
    changed = {}
    now = timezone.now()
    for item in values:
        line = lines.get(item["part"].id)
        if line is None:
            raise _field_error("lines", "Peça fora desta contagem.")
        line.counted_quantity = item["counted_quantity"]
        line.updated_at = now  # bulk_update não aplica auto_now
        changed[line.pk] = line
    if changed:
        StockCountLine.objects.bulk_update(
            list(changed.values()), ["counted_quantity", "updated_at"]
        )


@transaction.atomic
def close_count(*, count: StockCount, actor=None, request=None) -> StockCount:
    """Gera ajustes para que o stock fique igual ao contado.

    A diferença é calculada face ao stock no momento do fecho (inclui movimentos
    feitos durante a contagem). Linhas não contadas não geram ajuste.
    """
    count = StockCount.objects.select_for_update().get(pk=count.pk)
    if count.status != CountStatus.ABERTA:
        raise DomainError("A contagem já está fechada.", code="COUNT_CLOSED")
    lines = list(
        StockCountLine.objects.filter(count=count, counted_quantity__isnull=False).order_by()
    )
    # Todas as peças bloqueadas numa só consulta (ordem por pk: sem deadlocks).
    parts = lock_parts(line.part_id for line in lines)
    batch = MovementBatch()  # Oficina.allow_negative_stock lido no máximo uma vez
    now = timezone.now()
    adjusted_lines = []
    for line in lines:
        part = parts[line.part_id]
        delta = line.counted_quantity - part.quantity
        if delta == 0:
            continue
        line.adjustment = batch.add(
            part=part,
            movement_type=MovementType.AJUSTE_POS if delta > 0 else MovementType.AJUSTE_NEG,
            quantity=abs(delta),
            reference_type=ReferenceType.STOCK_COUNT,
            reference_id=count.id,
            reason="Contagem de inventário",
            actor=actor,
        )
        line.updated_at = now  # bulk_update não aplica auto_now
        adjusted_lines.append(line)
    batch.save()  # movimentos gravados antes das linhas que os referem
    if adjusted_lines:
        StockCountLine.objects.bulk_update(adjusted_lines, ["adjustment", "updated_at"])
    adjusted = len(adjusted_lines)
    count.status = CountStatus.FECHADA
    count.closed_at = timezone.now()
    count.save(update_fields=["status", "closed_at", "updated_at"])
    audit(
        "stock_count.closed",
        request=request,
        actor=actor,
        entity=count,
        changes={"adjustments": adjusted},
    )
    return count
