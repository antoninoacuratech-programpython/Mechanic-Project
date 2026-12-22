"""Regras de negócio: catálogo, orçamentos, OS e tarefas.

Princípios:
- totais calculados só aqui, com Decimal e arredondamento por linha;
- cada linha guarda o snapshot de descrição, preço e taxa;
- as linhas da OS só vêm de orçamentos aprovados: trabalho adicional exige nova
  aprovação do cliente;
- cada mudança de estado da OS fica no histórico e na auditoria.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers, status

from apps.accounts.models import Role, User
from apps.accounts.permissions_registry import has_permission
from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.models import Oficina
from apps.core.money import ZERO, line_amounts, money
from apps.core.services import next_document_number
from apps.customers.services import ensure_customer_active
from apps.files import services as file_services
from apps.inventory import services as inventory
from apps.inventory.models import MovementType, ReferenceType, StockMovement
from apps.mechanics.selectors import mechanic_for_user
from apps.vehicles.models import MileageSource
from apps.vehicles.services import record_mileage

from .models import (
    OPEN_PART_REQUEST,
    DiscountApproval,
    ItemType,
    OrderStatus,
    PartRequest,
    PartRequestStatus,
    QualityCheck,
    QualityResult,
    Quote,
    QuoteItem,
    QuoteStatus,
    ReceptionPhoto,
    ServiceCatalogItem,
    ServiceCategory,
    ServiceOrder,
    ServiceOrderItem,
    ServiceOrderStatusHistory,
    ServiceOrderTask,
    TaskStatus,
)

DEFAULT_QUOTE_VALIDITY_DAYS = 15
CLOSED_ORDER = (OrderStatus.CONCLUIDA, OrderStatus.ENTREGUE, OrderStatus.CANCELADA)


def _field_error(field: str, message: str) -> serializers.ValidationError:
    return serializers.ValidationError({field: [message]})


# --- Catálogo ----------------------------------------------------------


def save_category(*, name: str, category: ServiceCategory | None = None):
    category = category or ServiceCategory()
    category.name = name.strip()
    try:
        with transaction.atomic():
            category.save()
    except IntegrityError as exc:
        raise DomainError("Já existe uma categoria com este nome.", code="CATEGORY_EXISTS") from exc
    return category


_CATALOG_FIELDS = ("category", "code", "name", "default_price", "estimated_hours", "is_active")


def save_catalog_item(*, item: ServiceCatalogItem | None = None, request=None, **data):
    item = item or ServiceCatalogItem()
    for key, value in data.items():
        if key in _CATALOG_FIELDS:
            setattr(item, key, value.strip().upper() if key == "code" else value)
    if "name" in data:
        item.name = data["name"].strip()
    try:
        with transaction.atomic():
            item.save()
    except IntegrityError as exc:
        raise DomainError(
            "Já existe um serviço com este código.", code="CATALOG_CODE_EXISTS"
        ) from exc
    audit("catalog_item.saved", request=request, entity=item)
    return item


# --- Validações comuns ------------------------------------------------------------


def _validate_parties(values: dict) -> None:
    for field in ("customer", "vehicle"):
        if values.get(field) is None:
            raise _field_error(field, "Campo obrigatório.")
    ensure_customer_active(values["customer"])
    vehicle = values["vehicle"]
    if vehicle.customer_id != values["customer"].id:
        raise _field_error("vehicle", "O veículo não pertence a este cliente.")
    if not vehicle.is_active:
        raise DomainError("O veículo está desactivado.", code="VEHICLE_INACTIVE")


def _fill(values: dict, source) -> None:
    """Preenche cliente/veículo a partir de um documento de origem; recusa valores
    enviados que não correspondam."""
    for field in ("customer", "vehicle"):
        given = values.get(field)
        if given is not None and given != getattr(source, field):
            raise _field_error(field, "Não corresponde ao documento de origem.")
        values[field] = getattr(source, field)


def _default_vat() -> Decimal:
    rate = Oficina.get().default_vat_rate
    if rate is None:
        raise DomainError(
            "Configure a taxa de IVA nas configurações da oficina antes de criar orçamentos.",
            code="VAT_RATE_NOT_CONFIGURED",
        )
    return rate


# --- Linhas e totais ----------------------------------------------------


def _build_lines(items: list[dict]) -> list[dict]:
    lines = []
    default_vat = None
    for position, item in enumerate(items):
        catalog = item.get("service_item")
        part = item.get("part")
        if part is not None and item["item_type"] != ItemType.PART:
            raise _field_error("items", f"Linha {position + 1}: só linhas de peça levam peça.")
        source = part or catalog
        description = (item.get("description") or "").strip() or (source.name if source else "")
        if not description:
            raise _field_error("items", f"Linha {position + 1}: indique a descrição.")
        unit_price = item.get("unit_price")
        if unit_price is None:
            if source is None:
                raise _field_error("items", f"Linha {position + 1}: indique o preço.")
            unit_price = part.sale_price if part else catalog.default_price
        tax_rate = item.get("tax_rate")
        if tax_rate is None:
            default_vat = default_vat if default_vat is not None else _default_vat()
            tax_rate = default_vat
        quantity = item.get("quantity") or Decimal(1)
        discount = item.get("discount") or ZERO
        base, tax, total = line_amounts(quantity, unit_price, discount, tax_rate)
        lines.append(
            {
                "item_type": item["item_type"],
                "service_item": catalog,
                "part": part,
                "description": description,
                "quantity": quantity,
                "unit_price": money(unit_price),
                "discount": money(discount),
                "tax_rate": tax_rate,
                "line_subtotal": base,
                "line_tax": tax,
                "line_total": total,
                "position": position,
            }
        )
    return lines


def _apply_totals(document, items) -> None:
    items = list(items)
    document.subtotal = sum((i.line_subtotal for i in items), ZERO)
    document.discount_total = sum((i.discount for i in items), ZERO)
    document.tax_total = sum((i.line_tax for i in items), ZERO)
    document.total = sum((i.line_total for i in items), ZERO)


# --- Ordens de serviço: estados ------------------------------------------

# Transições manuais (pedidas pelo utilizador). APROVADA e AGUARDANDO_APROVACAO
# resultam dos orçamentos; a reabertura tem acção própria.
MANUAL_TRANSITIONS: dict[str, frozenset[str]] = {
    OrderStatus.ABERTA: frozenset({OrderStatus.EM_DIAGNOSTICO, OrderStatus.CANCELADA}),
    OrderStatus.EM_DIAGNOSTICO: frozenset({OrderStatus.CANCELADA}),
    OrderStatus.AGUARDANDO_APROVACAO: frozenset({OrderStatus.CANCELADA}),
    OrderStatus.APROVADA: frozenset({OrderStatus.EM_EXECUCAO, OrderStatus.CANCELADA}),
    OrderStatus.EM_EXECUCAO: frozenset(
        {OrderStatus.AGUARDANDO_PECAS, OrderStatus.CONTROLO_QUALIDADE}
    ),
    OrderStatus.AGUARDANDO_PECAS: frozenset({OrderStatus.EM_EXECUCAO}),
    # Sai do controlo de qualidade só pela inspecção registada (`quality_check`).
    OrderStatus.CONTROLO_QUALIDADE: frozenset(),
    OrderStatus.CONCLUIDA: frozenset({OrderStatus.ENTREGUE}),
    OrderStatus.ENTREGUE: frozenset(),
    OrderStatus.CANCELADA: frozenset(),
}

# Permissão exigida por estado de destino.
TRANSITION_PERMISSION = {
    OrderStatus.EM_DIAGNOSTICO: "service_orders.manage",
    OrderStatus.EM_EXECUCAO: "service_orders.execute",
    OrderStatus.AGUARDANDO_PECAS: "service_orders.execute",
    OrderStatus.CONTROLO_QUALIDADE: "service_orders.execute",
    OrderStatus.CONCLUIDA: "service_orders.quality",
    OrderStatus.ENTREGUE: "service_orders.deliver",
    OrderStatus.CANCELADA: "service_orders.cancel",
}


def _set_status(order: ServiceOrder, to: str, *, actor=None, reason="", request=None) -> None:
    previous = order.status
    order.status = to
    order.save()
    ServiceOrderStatusHistory.objects.create(
        service_order=order,
        from_status=previous,
        to_status=to,
        changed_by=actor,
        reason=reason,
    )
    audit(
        "service_order.status_changed",
        request=request,
        entity=order,
        changes={"from": previous, "to": to, **({"reason": reason} if reason else {})},
    )


def _ensure_open_order(order: ServiceOrder) -> None:
    if order.status in CLOSED_ORDER:
        raise DomainError(f"A OS está {order.get_status_display().lower()}.", code="ORDER_CLOSED")


@transaction.atomic
def create_order(
    *,
    actor=None,
    request=None,
    mileage_in: int | None = None,
    mileage_override_reason: str = "",
    **data,
) -> ServiceOrder:
    """Abre uma OS. Com `diagnostic`, os dados e a quilometragem vêm dele."""
    values = {key: data.get(key) for key in ("customer", "vehicle")}
    diagnostic = data.get("diagnostic")
    if diagnostic is not None:
        if hasattr(diagnostic, "service_order"):
            raise DomainError(
                "Este diagnóstico já tem uma OS.", code="DIAGNOSTIC_ALREADY_HAS_ORDER"
            )
        _fill(values, diagnostic)
        mileage_in = diagnostic.mileage_in
    elif mileage_in is None:
        raise _field_error("mileage_in", "Indique a quilometragem de entrada.")
    _validate_parties(values)
    responsible = data.get("responsible")
    if responsible is not None and not responsible.is_active:
        raise _field_error("responsible", "O responsável tem de estar activo.")

    order = ServiceOrder.objects.create(
        number=next_document_number(doc_type="OS", prefix="OS"),
        diagnostic=diagnostic,
        mileage_in=mileage_in,
        priority=data.get("priority") or "NORMAL",
        promised_at=data.get("promised_at"),
        responsible=responsible,
        customer_notes=(data.get("customer_notes") or "").strip(),
        internal_notes=(data.get("internal_notes") or "").strip(),
        customer_complaint=(
            (data.get("customer_complaint") or "").strip()
            or (diagnostic.customer_complaint if diagnostic is not None else "")
        ),
        fuel_level=data.get("fuel_level") or "",
        condition_notes=(data.get("condition_notes") or "").strip(),
        belongings=(data.get("belongings") or "").strip(),
        created_by=actor,
        **values,
    )
    if diagnostic is None:
        record_mileage(
            vehicle=order.vehicle,
            value=mileage_in,
            source=MileageSource.ORDER_IN,
            source_id=order.id,
            override_reason=mileage_override_reason,
            actor=actor,
            request=request,
        )
    ServiceOrderStatusHistory.objects.create(
        service_order=order, to_status=OrderStatus.ABERTA, changed_by=actor
    )
    # Diagnóstico com orçamentos ainda sem OS: passam a pertencer a esta OS.
    if diagnostic is not None:
        Quote.objects.filter(diagnostic=diagnostic, service_order__isnull=True).update(
            service_order=order
        )
        approved = list(Quote.objects.filter(service_order=order, status=QuoteStatus.APROVADO))
        for quote in approved:
            _copy_quote_items(quote, order)
        if approved:
            _set_status(
                order,
                OrderStatus.APROVADA,
                actor=actor,
                request=request,
                reason="Orçamento do diagnóstico já aprovado",
            )
    audit("service_order.created", request=request, entity=order)
    return order


_ORDER_EDITABLE = ("priority", "promised_at", "responsible", "customer_notes", "internal_notes")
# Dados da recepção: só se alteram enquanto a recepção não estiver validada.
RECEPTION_FIELDS = ("customer_complaint", "fuel_level", "condition_notes", "belongings")
MAX_RECEPTION_PHOTOS = 20


def _ensure_reception_open(order: ServiceOrder) -> None:
    if order.reception_validated_at is not None:
        raise DomainError(
            "A recepção já foi validada e não pode ser alterada.", code="RECEPTION_VALIDATED"
        )


def update_order(*, order: ServiceOrder, request=None, **data) -> ServiceOrder:
    _ensure_open_order(order)
    new_responsible = data.get("responsible")
    if (
        new_responsible is not None
        and new_responsible != order.responsible
        and not new_responsible.is_active
    ):
        raise _field_error("responsible", "O responsável tem de estar activo.")
    reception_changes = [
        key for key in RECEPTION_FIELDS if key in data and getattr(order, key) != data[key].strip()
    ]
    if reception_changes:
        _ensure_reception_open(order)
    changed = []
    for key in (*_ORDER_EDITABLE, *RECEPTION_FIELDS):
        if key in data:
            value = data[key].strip() if isinstance(data[key], str) else data[key]
            if getattr(order, key) != value:
                setattr(order, key, value)
                changed.append(key)
    order.save()
    if changed:
        audit(
            "service_order.changed",
            request=request,
            entity=order,
            changes={"fields": changed},
        )
    return order


@transaction.atomic
def transition_order(
    *,
    order: ServiceOrder,
    to: str,
    reason: str = "",
    mileage_out: int | None = None,
    actor=None,
    request=None,
    _allowed: frozenset | None = None,
) -> ServiceOrder:
    order = ServiceOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
    allowed = _allowed if _allowed is not None else MANUAL_TRANSITIONS[order.status]
    if to not in allowed:
        raise DomainError(
            f"Não é possível passar de {order.get_status_display()} a {OrderStatus(to).label}.",
            code="INVALID_TRANSITION",
            details={"from": order.status, "to": to},
        )
    reason = reason.strip()
    tasks = order.tasks.all()
    if to == OrderStatus.CANCELADA and not reason:
        raise _field_error("reason", "Indique o motivo do cancelamento.")
    if to == OrderStatus.CANCELADA and order.items.filter(issued_quantity__gt=0).exists():
        raise DomainError(
            "Há peças aplicadas nesta OS: devolva-as ao stock antes de cancelar.",
            code="ORDER_HAS_ISSUED_PARTS",
        )
    if to == OrderStatus.CANCELADA:
        # Pedidos de peças em aberto deixam de fazer sentido (e libertam as reservas).
        order.part_requests.filter(status__in=OPEN_PART_REQUEST).update(
            status=PartRequestStatus.CANCELADO,
            status_note="OS cancelada.",
            closed_by=actor,
            closed_at=timezone.now(),
            updated_at=timezone.now(),
        )
    if to == OrderStatus.EM_EXECUCAO:
        if not tasks.exists():
            raise DomainError(
                "Atribua pelo menos uma tarefa antes de iniciar a execução.", code="ORDER_NO_TASKS"
            )
        if order.status == OrderStatus.CONTROLO_QUALIDADE and not reason:
            raise _field_error("reason", "Indique o que falhou no controlo de qualidade.")
    finishing = to in (OrderStatus.CONTROLO_QUALIDADE, OrderStatus.CONCLUIDA)
    if finishing and tasks.exclude(status=TaskStatus.CONCLUIDA).exists():
        raise DomainError("Há tarefas por concluir.", code="ORDER_TASKS_PENDING")
    if to == OrderStatus.CONCLUIDA:
        if mileage_out is None:
            raise _field_error("mileage_out", "Indique a quilometragem de saída.")
        if mileage_out < order.mileage_in:
            raise _field_error("mileage_out", "Não pode ser inferior à quilometragem de entrada.")
        record_mileage(
            vehicle=order.vehicle,
            value=mileage_out,
            source=MileageSource.ORDER_OUT,
            source_id=order.id,
            actor=actor,
            request=request,
        )
        order.mileage_out = mileage_out
        order.completed_at = timezone.now()
    if to == OrderStatus.ENTREGUE:
        from apps.billing.services import ensure_deliverable

        ensure_deliverable(order)
        order.delivered_at = timezone.now()
    if to == OrderStatus.CANCELADA:
        order.cancel_reason = reason
    _set_status(order, to, actor=actor, reason=reason, request=request)
    return order


@transaction.atomic
def reopen_order(*, order: ServiceOrder, reason: str, actor=None, request=None) -> ServiceOrder:
    """CONCLUIDA/ENTREGUE → EM_EXECUCAO (Administrador, motivo obrigatório)."""
    if order.status not in (OrderStatus.CONCLUIDA, OrderStatus.ENTREGUE):
        raise DomainError("Só se reabrem OS concluídas ou entregues.", code="INVALID_TRANSITION")
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo da reabertura.")
    from apps.billing.services import ensure_reopenable

    ensure_reopenable(order)
    order.completed_at = None
    order.delivered_at = None
    _set_status(order, OrderStatus.EM_EXECUCAO, actor=actor, reason=reason.strip(), request=request)
    return order


# --- Peças da OS e stock -----------------------------------------------

# Estados em que a oficina retira ou devolve peças.
PARTS_STATUSES = (
    OrderStatus.APROVADA,
    OrderStatus.EM_EXECUCAO,
    OrderStatus.AGUARDANDO_PECAS,
    OrderStatus.CONTROLO_QUALIDADE,
)


def _qty(value: Decimal) -> str:
    return f"{value.normalize():f}"


def _locked_part_lines(order: ServiceOrder, lines: list[dict]) -> list[tuple]:
    if order.status not in PARTS_STATUSES:
        raise DomainError(
            "Só se movimentam peças em OS aprovadas ou em execução.",
            code="ORDER_NOT_IN_PROGRESS",
        )
    ids = [line["item"] for line in lines]
    if len(set(ids)) != len(ids):
        raise _field_error("lines", "Linha repetida.")
    items = {
        item.id: item
        # As peças são bloqueadas depois, todas de uma vez (`inventory.lock_parts`).
        for item in ServiceOrderItem.objects.select_for_update().filter(
            service_order=order, id__in=ids
        )
    }
    result = []
    for line in lines:
        item = items.get(line["item"])
        if item is None:
            raise _field_error("lines", "Linha não encontrada nesta OS.")
        if item.part_id is None:
            raise _field_error(
                "lines", f"«{item.description}» não está ligada a uma peça do stock."
            )
        result.append((item, line["quantity"]))
    return result


def _audit_parts(event: str, order: ServiceOrder, lines: list[dict], request) -> None:
    audit(
        event,
        request=request,
        entity=order,
        changes={
            "lines": [
                {"item": str(line["item"]), "quantity": str(line["quantity"])} for line in lines
            ]
        },
    )


@transaction.atomic
def issue_parts(*, order: ServiceOrder, lines: list[dict], actor=None, request=None):
    """Baixa de stock das peças aprovadas. Não se retira mais do que a quantidade
    aprovada: trabalho adicional exige novo orçamento."""
    order = ServiceOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
    pairs = _locked_part_lines(order, lines)
    # Peças bloqueadas numa só consulta, por pk (duas OS com as mesmas peças não
    # entram em deadlock); a configuração da oficina lê-se no máximo uma vez.
    parts = inventory.lock_parts(item.part_id for item, _ in pairs)
    reserved = reserved_for_others(parts.keys(), [item.id for item, _ in pairs])
    batch = inventory.MovementBatch()
    for item, quantity in pairs:
        _ensure_not_reserved(parts[item.part_id], quantity, reserved.get(item.part_id, ZERO))
        remaining = item.quantity - item.issued_quantity
        if quantity > remaining:
            raise DomainError(
                f"«{item.description}»: só faltam aplicar {_qty(remaining)} "
                f"de {_qty(item.quantity)}.",
                code="PART_QUANTITY_EXCEEDED",
                details={"item": str(item.id), "remaining": str(remaining)},
            )
        inventory.issue_stock(
            part=parts[item.part_id],
            quantity=quantity,
            reference_id=item.id,
            actor=actor,
            batch=batch,
        )
        item.issued_quantity += quantity
    batch.save()
    _save_issued(item for item, _ in pairs)
    _audit_parts("service_order.parts_issued", order, lines, request)
    return order


@transaction.atomic
def return_parts(
    *, order: ServiceOrder, lines: list[dict], reason: str = "", actor=None, request=None
):
    """Devolução ao stock de peças não aplicadas, ao custo a que saíram."""
    order = ServiceOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
    pairs = _locked_part_lines(order, lines)
    parts = inventory.lock_parts(item.part_id for item, _ in pairs)
    last_costs = _last_issue_costs([item.id for item, _ in pairs])
    batch = inventory.MovementBatch()
    for item, quantity in pairs:
        if quantity > item.issued_quantity:
            raise DomainError(
                f"«{item.description}»: só foram aplicadas {_qty(item.issued_quantity)}.",
                code="PART_QUANTITY_EXCEEDED",
                details={"item": str(item.id), "issued": str(item.issued_quantity)},
            )
        part = parts[item.part_id]
        inventory.return_stock(
            part=part,
            quantity=quantity,
            unit_cost=last_costs.get(item.id, part.average_cost),
            reference_id=item.id,
            reason=reason.strip() or f"Devolução da OS {order.number}",
            actor=actor,
            batch=batch,
        )
        item.issued_quantity -= quantity
    batch.save()
    _save_issued(item for item, _ in pairs)
    _audit_parts("service_order.parts_returned", order, lines, request)
    return order


def _last_issue_costs(item_ids: list) -> dict:
    """Custo unitário da última saída de cada linha da OS, numa só consulta."""
    costs: dict = {}
    rows = (
        StockMovement.objects.filter(
            reference_type=ReferenceType.SERVICE_ORDER_ITEM,
            reference_id__in=item_ids,
            movement_type=MovementType.SAIDA,
        )
        .order_by("reference_id", "-created_at")
        .values_list("reference_id", "unit_cost")
    )
    for reference_id, unit_cost in rows:
        costs.setdefault(reference_id, unit_cost)  # a primeira de cada linha é a mais recente
    return costs


def _save_issued(items) -> None:
    items = list(items)
    now = timezone.now()
    for item in items:
        item.updated_at = now  # bulk_update não aplica auto_now
    ServiceOrderItem.objects.bulk_update(items, ["issued_quantity", "updated_at"])


def _recompute_order_totals(order: ServiceOrder) -> None:
    _apply_totals(order, order.items.all())
    order.save(update_fields=["subtotal", "discount_total", "tax_total", "total", "updated_at"])


def _copy_quote_items(quote: Quote, order: ServiceOrder) -> None:
    """Snapshot das linhas aprovadas para a OS."""
    start = order.items.count()  # uma consulta, não uma por linha
    ServiceOrderItem.objects.bulk_create(
        [
            ServiceOrderItem(
                service_order=order,
                quote_item=item,
                item_type=item.item_type,
                service_item_id=item.service_item_id,
                part_id=item.part_id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount=item.discount,
                tax_rate=item.tax_rate,
                line_subtotal=item.line_subtotal,
                line_tax=item.line_tax,
                line_total=item.line_total,
                position=start + index,
            )
            for index, item in enumerate(quote.items.all())
        ]
    )
    _recompute_order_totals(order)


# --- Orçamentos ----------------------------------------------------------


def _ensure_editable_quote(quote: Quote) -> None:
    if quote.status not in (QuoteStatus.RASCUNHO, QuoteStatus.ENVIADO):
        raise DomainError(
            f"O orçamento está {quote.get_status_display().lower()} e não pode ser alterado.",
            code="QUOTE_LOCKED",
        )


def _replace_quote_items(quote: Quote, items: list[dict]) -> None:
    lines = _build_lines(items)
    quote.items.all().delete()
    created = QuoteItem.objects.bulk_create([QuoteItem(quote=quote, **line) for line in lines])
    _apply_totals(quote, created)
    quote.save()


@transaction.atomic
def create_quote(*, actor=None, request=None, items=None, **data) -> Quote:
    values = {key: data.get(key) for key in ("customer", "vehicle")}
    order = data.get("service_order")
    diagnostic = data.get("diagnostic")
    if order is not None:
        _ensure_open_order(order)
        if order.quotes.filter(status__in=(QuoteStatus.RASCUNHO, QuoteStatus.ENVIADO)).exists():
            raise DomainError(
                "Esta OS já tem um orçamento por decidir.", code="QUOTE_PENDING_FOR_ORDER"
            )
        _fill(values, order)
        diagnostic = diagnostic or order.diagnostic
    elif diagnostic is not None:
        _fill(values, diagnostic)
        order = getattr(diagnostic, "service_order", None)
    _validate_parties(values)
    validity = Oficina.get().quote_validity_days or DEFAULT_QUOTE_VALIDITY_DAYS
    quote = Quote.objects.create(
        number=next_document_number(doc_type="ORC", prefix="ORC"),
        diagnostic=diagnostic,
        service_order=order,
        valid_until=data.get("valid_until") or timezone.localdate() + timedelta(days=validity),
        notes=(data.get("notes") or "").strip(),
        created_by=actor,
        **values,
    )
    _replace_quote_items(quote, items or [])
    audit("quote.created", request=request, entity=quote)
    return quote


@transaction.atomic
def update_quote(*, quote: Quote, request=None, items=None, **data) -> Quote:
    """Editar um orçamento enviado cria uma nova revisão e volta a rascunho."""
    _ensure_editable_quote(quote)
    if quote.status == QuoteStatus.ENVIADO:
        quote.status = QuoteStatus.RASCUNHO
        quote.revision += 1
        quote.sent_at = None
    if "notes" in data:
        quote.notes = data["notes"].strip()
    if data.get("valid_until"):
        quote.valid_until = data["valid_until"]
    quote.save()
    if items is not None:
        _replace_quote_items(quote, items)
    audit(
        "quote.changed",
        request=request,
        entity=quote,
        changes={"revision": quote.revision},
    )
    return quote


def _expire_if_overdue(quote: Quote) -> None:
    if quote.valid_until < timezone.localdate():
        quote.status = QuoteStatus.EXPIRADO
        quote.save(update_fields=["status", "updated_at"])
        raise DomainError(
            "O orçamento expirou. Reveja a validade e envie uma nova revisão.",
            code="QUOTE_EXPIRED",
        )


def _ensure_ready_quote(quote: Quote, actor) -> None:
    if not quote.items.exists():
        raise DomainError("O orçamento não tem linhas.", code="QUOTE_EMPTY")
    _ensure_discount_allowed(quote, actor)
    if quote.valid_until < timezone.localdate():
        raise _field_error("valid_until", "A validade já passou.")


@transaction.atomic
def send_quote(*, quote: Quote, actor=None, request=None) -> Quote:
    if quote.status != QuoteStatus.RASCUNHO:
        raise DomainError("Só se enviam orçamentos em rascunho.", code="INVALID_TRANSITION")
    _ensure_ready_quote(quote, actor)
    quote.status = QuoteStatus.ENVIADO
    quote.sent_at = timezone.now()
    quote.save(update_fields=["status", "sent_at", "updated_at"])
    order = quote.service_order
    if order is not None and order.status in (
        OrderStatus.ABERTA,
        OrderStatus.EM_DIAGNOSTICO,
        OrderStatus.EM_EXECUCAO,
    ):
        reason = f"Orçamento {quote.number} enviado ao cliente"
        if order.status == OrderStatus.EM_EXECUCAO:
            reason = f"Trabalho adicional: {reason.lower()}"
        _set_status(
            order, OrderStatus.AGUARDANDO_APROVACAO, actor=actor, reason=reason, request=request
        )
    audit("quote.sent", request=request, entity=quote)
    return quote


def decide_quote(
    *,
    quote: Quote,
    approve: bool,
    channel: str = "",
    decided_by_name: str = "",
    reason: str = "",
    actor=None,
    request=None,
) -> Quote:
    """A oficina confirma ou rejeita o orçamento; o cliente não tem acesso ao sistema.

    Aceita rascunhos: não é preciso enviar primeiro. Sem `decided_by_name`, fica
    registado quem confirmou na oficina."""
    if quote.status not in (QuoteStatus.RASCUNHO, QuoteStatus.ENVIADO):
        raise DomainError("Este orçamento já foi decidido.", code="INVALID_TRANSITION")
    if quote.status == QuoteStatus.ENVIADO:
        # Fora da transacção: a marcação "Expirado" tem de ficar gravada mesmo com o erro.
        _expire_if_overdue(quote)
    elif approve:
        # As mesmas condições que o envio exige.
        _ensure_ready_quote(quote, actor)
    if not approve and not reason.strip():
        raise _field_error("reason", "Indique o motivo da rejeição.")
    if not decided_by_name.strip() and actor is not None:
        decided_by_name = actor.full_name
    with transaction.atomic():
        return _record_decision(
            quote=quote,
            approve=approve,
            channel=channel,
            decided_by_name=decided_by_name,
            reason=reason,
            actor=actor,
            request=request,
        )


def _record_decision(*, quote, approve, channel, decided_by_name, reason, actor, request) -> Quote:
    quote.status = QuoteStatus.APROVADO if approve else QuoteStatus.REJEITADO
    quote.decided_at = timezone.now()
    quote.decision_channel = channel
    quote.decided_by_name = decided_by_name.strip()
    quote.decision_recorded_by = actor
    quote.rejection_reason = "" if approve else reason.strip()
    quote.save()

    order = quote.service_order
    if order is not None and order.status not in CLOSED_ORDER:
        if approve:
            _copy_quote_items(quote, order)
            # Com trabalho já em curso, as linhas somam-se sem parar a execução.
            if order.status in EXCEPTIONAL_START_FROM:
                channel_label = quote.get_decision_channel_display()
                _set_status(
                    order,
                    OrderStatus.APROVADA,
                    actor=actor,
                    request=request,
                    reason=f"Orçamento {quote.number} aprovado"
                    + (f" ({channel_label})" if channel_label else ""),
                )
        elif order.status == OrderStatus.AGUARDANDO_APROVACAO and order.items.exists():
            # Trabalho adicional rejeitado: a OS continua com o que já estava aprovado.
            _set_status(
                order,
                OrderStatus.APROVADA,
                actor=actor,
                request=request,
                reason=f"Trabalho adicional rejeitado: {reason.strip()}",
            )
    audit(
        "quote.approved" if approve else "quote.rejected",
        request=request,
        entity=quote,
        changes={"channel": channel, "by": quote.decided_by_name},
    )
    return quote


def _free_diagnostic(quote: Quote):
    """O diagnóstico do orçamento, se ainda não tiver OS."""
    diagnostic = quote.diagnostic
    if diagnostic is None or hasattr(diagnostic, "service_order"):
        return None
    return diagnostic


@transaction.atomic
def create_order_from_quote(
    *,
    quote: Quote,
    mileage_in: int | None = None,
    actor=None,
    request=None,
    **data,
) -> ServiceOrder:
    """Orçamento aprovado sem OS → OS já aprovada com as linhas do orçamento."""
    if quote.status != QuoteStatus.APROVADO:
        raise DomainError("O orçamento tem de estar aprovado.", code="QUOTE_NOT_APPROVED")
    if quote.service_order_id:
        raise DomainError("Este orçamento já tem OS.", code="QUOTE_ALREADY_HAS_ORDER")
    order = create_order(
        actor=actor,
        request=request,
        mileage_in=mileage_in,
        customer=quote.customer,
        vehicle=quote.vehicle,
        diagnostic=_free_diagnostic(quote),
        **data,
    )
    quote.refresh_from_db()
    if quote.service_order_id is None:
        quote.service_order = order
        quote.save(update_fields=["service_order", "updated_at"])
        _copy_quote_items(quote, order)
        _set_status(
            order,
            OrderStatus.APROVADA,
            actor=actor,
            request=request,
            reason=f"Criada a partir do orçamento aprovado {quote.number}",
        )
    return order


# --- Tarefas ------------------------------------------------------------

_TASK_ORDER_STATES = (
    OrderStatus.APROVADA,
    OrderStatus.EM_EXECUCAO,
    OrderStatus.AGUARDANDO_PECAS,
    OrderStatus.CONTROLO_QUALIDADE,
)


def _validate_mechanic(mechanic) -> None:
    if not mechanic.is_active:
        raise _field_error("mechanic", "O mecânico tem de estar activo.")


def create_task(*, order: ServiceOrder, mechanic, title: str, request=None, **data):
    if order.status not in _TASK_ORDER_STATES:
        raise DomainError(
            "Só se atribuem tarefas a OS aprovadas ou em execução.", code="ORDER_NOT_APPROVED"
        )
    _validate_mechanic(mechanic)
    task = ServiceOrderTask.objects.create(
        service_order=order,
        mechanic=mechanic,
        title=title.strip(),
        service_item=data.get("service_item"),
        estimated_hours=data.get("estimated_hours"),
    )
    audit("task.created", request=request, entity=task)
    return task


def update_task(*, task: ServiceOrderTask, request=None, **data):
    if task.status == TaskStatus.CONCLUIDA:
        raise DomainError("A tarefa está concluída.", code="TASK_LOCKED")
    if "mechanic" in data and data["mechanic"] != task.mechanic:
        if task.status != TaskStatus.PENDENTE:
            raise DomainError("Só se reatribuem tarefas pendentes.", code="TASK_LOCKED")
        _validate_mechanic(data["mechanic"])
        task.mechanic = data["mechanic"]
    for key in ("title", "estimated_hours", "notes"):
        if key in data:
            setattr(task, key, data[key].strip() if isinstance(data[key], str) else data[key])
    task.save()
    audit("task.changed", request=request, entity=task)
    return task


def delete_task(*, task: ServiceOrderTask, request=None) -> None:
    if task.status != TaskStatus.PENDENTE or task.worked_seconds:
        raise DomainError(
            "Só se removem tarefas pendentes sem tempo registado.", code="TASK_LOCKED"
        )
    audit("task.deleted", request=request, entity=task)
    task.delete()


def _ensure_own_task(task: ServiceOrderTask, user: User) -> None:
    if user.role != Role.MECHANIC:
        return
    mechanic = mechanic_for_user(user)
    if mechanic is None or task.mechanic_id != mechanic.id:
        raise DomainError(
            "Só pode registar trabalho nas suas tarefas.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def _stop_clock(task: ServiceOrderTask, now) -> None:
    if task.running_since:
        task.worked_seconds += int((now - task.running_since).total_seconds())
        task.running_since = None


@transaction.atomic
def work_on_task(*, task: ServiceOrderTask, action: str, user: User, request=None):
    """start / pause / complete com contagem de tempo (UC-10)."""
    task = (
        ServiceOrderTask.objects.select_for_update(of=("self",))
        .select_related("service_order", "mechanic")
        .get(pk=task.pk)
    )
    _ensure_own_task(task, user)
    now = timezone.now()
    if action == "start":
        if task.service_order.status != OrderStatus.EM_EXECUCAO:
            raise DomainError("A OS não está em execução.", code="ORDER_NOT_IN_PROGRESS")
        if task.status not in (TaskStatus.PENDENTE, TaskStatus.PAUSADA):
            raise DomainError("A tarefa não pode ser iniciada.", code="INVALID_TRANSITION")
        running = ServiceOrderTask.objects.filter(
            mechanic=task.mechanic, status=TaskStatus.EM_CURSO
        ).exclude(pk=task.pk)
        if running.exists():
            raise DomainError(
                "O mecânico já tem outra tarefa em curso. Pause-a primeiro.",
                code="TASK_ALREADY_RUNNING",
            )
        task.status = TaskStatus.EM_CURSO
        task.running_since = now
        task.started_at = task.started_at or now
    elif action == "pause":
        if task.status != TaskStatus.EM_CURSO:
            raise DomainError("A tarefa não está em curso.", code="INVALID_TRANSITION")
        _stop_clock(task, now)
        task.status = TaskStatus.PAUSADA
    elif action == "complete":
        if task.status not in (TaskStatus.EM_CURSO, TaskStatus.PAUSADA):
            raise DomainError("Inicie a tarefa antes de a concluir.", code="INVALID_TRANSITION")
        _stop_clock(task, now)
        task.status = TaskStatus.CONCLUIDA
        task.finished_at = now
    else:  # pragma: no cover - validado no serializer
        raise ValueError(action)
    task.save()
    audit(f"task.{action}", request=request, entity=task)
    return task


def _worked_seconds(task: ServiceOrderTask, now=None) -> int:
    """Tempo das sessões terminadas mais a sessão em curso (relógio a correr)."""
    seconds = task.worked_seconds
    if task.running_since:
        seconds += int(((now or timezone.now()) - task.running_since).total_seconds())
    return seconds


def worked_hours(task: ServiceOrderTask) -> Decimal:
    return money(Decimal(_worked_seconds(task)) / Decimal(3600))


def order_worked_hours(order: ServiceOrder) -> Decimal:
    """Soma das tarefas da OS (incluindo relógios em curso), a partir de
    `order.tasks.all()` — sem consulta extra quando as tarefas vêm prefetchadas."""
    now = timezone.now()
    seconds = sum(_worked_seconds(task, now) for task in order.tasks.all())
    return money(Decimal(seconds) / Decimal(3600))


# --- Recepção do veículo ---------------------------------------------------------------


@transaction.atomic
def validate_reception(*, order: ServiceOrder, actor=None, request=None) -> ServiceOrder:
    """Fecha a recepção: a partir daqui os dados e fotografias de entrada não mudam."""
    order = ServiceOrder.objects.select_for_update().get(pk=order.pk)
    _ensure_reception_open(order)
    if order.status == OrderStatus.CANCELADA:
        raise DomainError("A OS está cancelada.", code="ORDER_CLOSED")
    if not order.customer_complaint.strip():
        raise _field_error("customer_complaint", "Descreva a reclamação do cliente.")
    order.reception_validated_at = timezone.now()
    order.reception_validated_by = actor
    order.save(update_fields=["reception_validated_at", "reception_validated_by", "updated_at"])
    audit("service_order.reception_validated", request=request, entity=order)
    return order


@transaction.atomic
def add_reception_photo(
    *, order: ServiceOrder, upload, caption: str = "", actor=None, request=None
) -> ReceptionPhoto:
    order = ServiceOrder.objects.select_for_update().get(pk=order.pk)
    _ensure_reception_open(order)
    if order.reception_photos.count() >= MAX_RECEPTION_PHOTOS:
        raise DomainError(
            f"Máximo de {MAX_RECEPTION_PHOTOS} fotografias por recepção.",
            code="PHOTO_LIMIT_REACHED",
        )
    stored = file_services.store_file(module="reception", upload=upload, actor=actor)
    photo = ReceptionPhoto.objects.create(service_order=order, file=stored, caption=caption.strip())
    audit("service_order.reception_photo_added", request=request, entity=photo)
    return photo


@transaction.atomic
def remove_reception_photo(*, photo: ReceptionPhoto, request=None) -> None:
    _ensure_reception_open(photo.service_order)
    audit("service_order.reception_photo_removed", request=request, entity=photo)
    stored = photo.file
    photo.delete()
    file_services.delete_file(stored)


# --- Descontos com limite de autorização -----------------------------------------------

PROOF_TYPES = frozenset({"image/jpeg", "image/png", "image/webp", "application/pdf"})


def quote_discount_percent(quote: Quote) -> Decimal:
    """Desconto em % do valor bruto (antes de descontos e sem imposto)."""
    gross = quote.subtotal + quote.discount_total
    if gross <= 0 or quote.discount_total <= 0:
        return Decimal("0.00")
    return (quote.discount_total * 100 / gross).quantize(Decimal("0.01"))


def discount_limit_for(user) -> Decimal | None:
    """Limite do utilizador; `None` para quem aprova descontos (sem limite)."""
    if user is None or has_permission(user.role, "quotes.approve_discount"):
        return None
    return user.discount_limit


def _ensure_discount_allowed(quote: Quote, actor) -> None:
    percent = quote_discount_percent(quote)
    limit = discount_limit_for(actor)
    if percent == 0 or limit is None or percent <= limit:
        return
    approved = quote.discount_approved_percent
    if (
        quote.discount_approval == DiscountApproval.APROVADO
        and approved is not None
        and percent <= approved
    ):
        return
    raise DomainError(
        f"O desconto de {percent} % excede o seu limite de {limit} %: peça aprovação ao gerente.",
        code="DISCOUNT_APPROVAL_REQUIRED",
        details={"percent": str(percent), "limit": str(limit)},
    )


@transaction.atomic
def request_discount_approval(*, quote: Quote, note: str = "", actor=None, request=None) -> Quote:
    quote = Quote.objects.select_for_update().get(pk=quote.pk)
    _ensure_editable_quote(quote)
    if quote_discount_percent(quote) == 0:
        raise DomainError("O orçamento não tem desconto.", code="NO_DISCOUNT")
    if quote.discount_approval == DiscountApproval.PENDENTE:
        raise DomainError(
            "Já há um pedido de aprovação pendente.", code="DISCOUNT_ALREADY_REQUESTED"
        )
    quote.discount_approval = DiscountApproval.PENDENTE
    quote.discount_requested_by = actor
    quote.discount_requested_at = timezone.now()
    quote.discount_request_note = note.strip()
    quote.discount_decided_by = None
    quote.discount_decided_at = None
    quote.discount_decision_note = ""
    quote.discount_approved_percent = None
    quote.save()
    audit(
        "quote.discount_requested",
        request=request,
        entity=quote,
        changes={"percent": str(quote_discount_percent(quote))},
    )
    return quote


@transaction.atomic
def decide_discount(
    *, quote: Quote, approve: bool, note: str = "", actor=None, request=None
) -> Quote:
    """O gerente aprova ou recusa o desconto; quem pediu não decide (segregação)."""
    quote = Quote.objects.select_for_update().get(pk=quote.pk)
    if quote.discount_approval != DiscountApproval.PENDENTE:
        raise DomainError("Não há pedido de aprovação pendente.", code="NO_DISCOUNT_REQUEST")
    if actor is not None and quote.discount_requested_by_id == actor.pk:
        raise DomainError(
            "Quem pede a aprovação não a pode decidir.",
            code="SELF_APPROVAL_NOT_ALLOWED",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if not approve and not note.strip():
        raise _field_error("note", "Indique o motivo da recusa.")
    percent = quote_discount_percent(quote)
    quote.discount_approval = DiscountApproval.APROVADO if approve else DiscountApproval.REJEITADO
    quote.discount_decided_by = actor
    quote.discount_decided_at = timezone.now()
    quote.discount_decision_note = note.strip()
    quote.discount_approved_percent = percent if approve else None
    quote.save()
    audit(
        "quote.discount_approved" if approve else "quote.discount_rejected",
        request=request,
        entity=quote,
        changes={"percent": str(percent), "note": note.strip()},
    )
    return quote


@transaction.atomic
def attach_decision_proof(*, quote: Quote, upload, actor=None, request=None) -> Quote:
    """Guarda o comprovativo da decisão do cliente; uma vez guardado, não muda."""
    quote = Quote.objects.select_for_update().get(pk=quote.pk)
    if quote.status not in (QuoteStatus.APROVADO, QuoteStatus.REJEITADO):
        raise DomainError(
            "O comprovativo junta-se depois de registar a decisão.", code="QUOTE_NOT_DECIDED"
        )
    if quote.decision_proof_id:
        raise DomainError("O comprovativo já foi guardado.", code="PROOF_ALREADY_STORED")
    quote.decision_proof = file_services.store_file(
        module="quote_proofs", upload=upload, actor=actor, allowed=PROOF_TYPES
    )
    quote.save(update_fields=["decision_proof", "updated_at"])
    audit("quote.proof_attached", request=request, entity=quote)
    return quote


# --- Início excepcional ----------------------------------------------------------------

EXCEPTIONAL_START_FROM = (
    OrderStatus.ABERTA,
    OrderStatus.EM_DIAGNOSTICO,
    OrderStatus.AGUARDANDO_APROVACAO,
)


@transaction.atomic
def exceptional_start(*, order: ServiceOrder, reason: str, actor=None, request=None):
    """Autoriza os trabalhos sem orçamento aprovado, com motivo documentado.

    A OS passa a Aprovada: o Chefe distribui as tarefas e inicia a execução
    pelo fluxo normal.
    """
    order = ServiceOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
    if order.status not in EXCEPTIONAL_START_FROM:
        raise DomainError(
            "Só se autoriza o início excepcional antes da aprovação do orçamento.",
            code="INVALID_TRANSITION",
        )
    reason = reason.strip()
    if not reason:
        raise _field_error("reason", "Indique o motivo da autorização excepcional.")
    order.exceptional_start_reason = reason
    order.exceptional_start_by = actor
    order.exceptional_start_at = timezone.now()
    _set_status(
        order,
        OrderStatus.APROVADA,
        actor=actor,
        reason=f"Início excepcional autorizado: {reason}",
        request=request,
    )
    audit(
        "service_order.exceptional_start",
        request=request,
        entity=order,
        changes={"reason": reason},
    )
    return order


# --- Pedidos e reservas de peças ---------------------------------------------------------


def reserved_for_others(part_ids, item_ids=()) -> dict:
    """Quantidade reservada por peça, sem contar as reservas das linhas `item_ids`."""
    from django.db.models import Sum

    rows = (
        PartRequest.objects.filter(status=PartRequestStatus.RESERVADO, item__part_id__in=part_ids)
        .exclude(item_id__in=item_ids)
        .values("item__part_id")
        .annotate(total=Sum("quantity"))
    )
    return {row["item__part_id"]: row["total"] for row in rows}


def _ensure_not_reserved(part, quantity: Decimal, reserved: Decimal) -> None:
    """Uma saída não pode consumir stock reservado para outra OS."""
    if reserved <= 0:
        return
    free = part.quantity - reserved
    if quantity > free:
        raise DomainError(
            f"Stock de {part.name} reservado para outros pedidos: livre {_qty(max(free, ZERO))}.",
            code="STOCK_RESERVED",
            details={"available": str(max(free, ZERO)), "reserved": str(reserved)},
        )


def _open_requested(item: ServiceOrderItem, exclude=None) -> Decimal:
    from django.db.models import Sum

    queryset = item.part_requests.filter(status__in=OPEN_PART_REQUEST)
    if exclude is not None:
        queryset = queryset.exclude(pk=exclude.pk)
    return queryset.aggregate(total=Sum("quantity"))["total"] or ZERO


def _locked_request(request_obj: PartRequest) -> PartRequest:
    return (
        PartRequest.objects.select_for_update(of=("self",))
        .select_related("item", "service_order")
        .get(pk=request_obj.pk)
    )


def _ensure_request_status(part_request: PartRequest, *allowed: str) -> None:
    if part_request.status not in allowed:
        raise DomainError(
            f"O pedido está «{part_request.get_status_display()}».",
            code="INVALID_TRANSITION",
        )


@transaction.atomic
def create_part_request(
    *,
    order: ServiceOrder,
    item: ServiceOrderItem,
    quantity: Decimal,
    task: ServiceOrderTask | None = None,
    note: str = "",
    actor=None,
    request=None,
) -> PartRequest:
    """O Mecânico pede peças de uma linha aprovada; o Chefe (ou a Direcção) que pede
    não precisa de validar o próprio pedido."""
    order = ServiceOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
    if order.status not in PARTS_STATUSES:
        raise DomainError(
            "Só se pedem peças em OS aprovadas ou em execução.", code="ORDER_NOT_IN_PROGRESS"
        )
    item = ServiceOrderItem.objects.select_for_update().get(pk=item.pk)
    if item.service_order_id != order.pk:
        raise _field_error("item", "Linha não encontrada nesta OS.")
    if item.part_id is None:
        raise _field_error("item", f"«{item.description}» não está ligada a uma peça do stock.")
    if task is not None and task.service_order_id != order.pk:
        raise _field_error("task", "Tarefa não encontrada nesta OS.")
    if quantity <= 0:
        raise _field_error("quantity", "A quantidade tem de ser positiva.")
    remaining = item.quantity - item.issued_quantity - _open_requested(item)
    if quantity > remaining:
        raise DomainError(
            f"«{item.description}»: só se podem pedir {_qty(max(remaining, ZERO))} "
            f"de {_qty(item.quantity)} aprovadas (trabalho adicional exige novo orçamento).",
            code="PART_QUANTITY_EXCEEDED",
            details={"item": str(item.id), "remaining": str(max(remaining, ZERO))},
        )
    auto_validated = actor is not None and has_permission(actor.role, "part_requests.validate")
    now = timezone.now()
    part_request = PartRequest.objects.create(
        service_order=order,
        item=item,
        task=task,
        quantity=quantity,
        note=note.strip(),
        requested_by=actor,
        status=PartRequestStatus.VALIDADO if auto_validated else PartRequestStatus.PENDENTE,
        validated_by=actor if auto_validated else None,
        validated_at=now if auto_validated else None,
    )
    audit(
        "part_request.created",
        request=request,
        entity=part_request,
        changes={"item": str(item.id), "quantity": str(quantity)},
    )
    return part_request


@transaction.atomic
def validate_part_request(
    *, part_request: PartRequest, approve: bool, note: str = "", actor=None, request=None
) -> PartRequest:
    part_request = _locked_request(part_request)
    _ensure_request_status(part_request, PartRequestStatus.PENDENTE)
    if not approve and not note.strip():
        raise _field_error("note", "Indique o motivo da rejeição.")
    now = timezone.now()
    if approve:
        part_request.status = PartRequestStatus.VALIDADO
        part_request.validated_by = actor
        part_request.validated_at = now
    else:
        part_request.status = PartRequestStatus.REJEITADO
        part_request.status_note = note.strip()
        part_request.closed_by = actor
        part_request.closed_at = now
    part_request.save()
    audit(
        "part_request.validated" if approve else "part_request.rejected",
        request=request,
        entity=part_request,
        changes={"note": note.strip()},
    )
    return part_request


@transaction.atomic
def reserve_part_request(*, part_request: PartRequest, actor=None, request=None) -> PartRequest:
    """Reserva o stock livre; sem stock suficiente, o pedido fica a aguardar compra."""
    part_request = _locked_request(part_request)
    _ensure_request_status(part_request, PartRequestStatus.VALIDADO, PartRequestStatus.SEM_STOCK)
    part = inventory.lock_parts([part_request.item.part_id])[part_request.item.part_id]
    reserved = reserved_for_others([part.pk]).get(part.pk, ZERO)
    free = part.quantity - reserved
    now = timezone.now()
    if part_request.quantity <= free:
        part_request.status = PartRequestStatus.RESERVADO
        part_request.status_note = ""
        part_request.reserved_by = actor
        part_request.reserved_at = now
        event = "part_request.reserved"
    else:
        part_request.status = PartRequestStatus.SEM_STOCK
        part_request.status_note = (
            f"Stock livre {_qty(max(free, ZERO))}, pedido {_qty(part_request.quantity)}."
        )
        event = "part_request.out_of_stock"
    part_request.save()
    audit(event, request=request, entity=part_request, changes={"free": str(free)})
    return part_request


@transaction.atomic
def deliver_part_request(*, part_request: PartRequest, actor=None, request=None) -> PartRequest:
    """Entrega ao mecânico: saída de stock da linha da OS."""
    part_request = _locked_request(part_request)
    _ensure_request_status(part_request, PartRequestStatus.VALIDADO, PartRequestStatus.RESERVADO)
    # A reserva deste pedido deixa de contar antes da saída (é a mesma linha).
    issue_parts(
        order=part_request.service_order,
        lines=[{"item": part_request.item_id, "quantity": part_request.quantity}],
        actor=actor,
        request=request,
    )
    part_request.status = PartRequestStatus.ENTREGUE
    part_request.delivered_by = actor
    part_request.delivered_at = timezone.now()
    part_request.save()
    audit("part_request.delivered", request=request, entity=part_request)
    return part_request


@transaction.atomic
def cancel_part_request(
    *, part_request: PartRequest, reason: str = "", actor=None, request=None
) -> PartRequest:
    """Cancela um pedido em aberto (liberta a reserva). Quem pediu ou quem valida."""
    part_request = _locked_request(part_request)
    _ensure_request_status(part_request, *OPEN_PART_REQUEST)
    if (
        actor is not None
        and part_request.requested_by_id != actor.pk
        and not has_permission(actor.role, "part_requests.validate")
        and not has_permission(actor.role, "inventory.issue")
    ):
        raise DomainError(
            "Só quem pediu, o Chefe ou o Armazém cancelam o pedido.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    part_request.status = PartRequestStatus.CANCELADO
    part_request.status_note = reason.strip()
    part_request.closed_by = actor
    part_request.closed_at = timezone.now()
    part_request.save()
    audit("part_request.cancelled", request=request, entity=part_request)
    return part_request


# --- Controlo de qualidade -------------------------------------------------------------

QUALITY_CHECKLIST = (
    "Trabalhos aprovados executados",
    "Peças substituídas guardadas para o cliente",
    "Sem fugas (óleo, água, combustível)",
    "Aperto de rodas e parafusos verificado",
    "Luzes e avisos do painel sem anomalias",
    "Níveis de fluidos correctos",
    "Teste de estrada / funcionamento",
    "Veículo limpo e sem danos novos",
)

QUALITY_EXITS = frozenset({OrderStatus.CONCLUIDA, OrderStatus.EM_EXECUCAO})


def _normalized_checklist(items: list[dict]) -> list[dict]:
    """Cada ponto da checklist respondido uma vez, pela ordem da checklist."""
    answers = {}
    for item in items:
        label = item["label"].strip()
        if label not in QUALITY_CHECKLIST:
            raise _field_error("items", f"Ponto desconhecido na checklist: «{label}».")
        if label in answers:
            raise _field_error("items", f"Ponto repetido: «{label}».")
        answers[label] = {"label": label, "ok": item["ok"], "note": item.get("note", "").strip()}
    missing = [label for label in QUALITY_CHECKLIST if label not in answers]
    if missing:
        raise _field_error("items", f"Responda a todos os pontos (falta «{missing[0]}»).")
    return [answers[label] for label in QUALITY_CHECKLIST]


@transaction.atomic
def quality_check(
    *,
    order: ServiceOrder,
    approve: bool,
    items: list[dict],
    notes: str = "",
    road_test: bool = False,
    mileage_out: int | None = None,
    actor=None,
    request=None,
) -> ServiceOrder:
    """Inspecção do controlo de qualidade.

    Aprovada: a OS fica concluída (km de saída). Reprovada: volta à execução com o
    motivo. Quem trabalhou na OS não inspecciona o próprio trabalho.
    """
    order = ServiceOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
    if order.status != OrderStatus.CONTROLO_QUALIDADE:
        raise DomainError("A OS não está em controlo de qualidade.", code="INVALID_TRANSITION")
    mechanic = mechanic_for_user(actor) if actor is not None else None
    if mechanic is not None and order.tasks.filter(mechanic=mechanic).exists():
        raise DomainError(
            "Quem executou trabalho nesta OS não faz o controlo de qualidade.",
            code="SELF_INSPECTION_NOT_ALLOWED",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    checklist = _normalized_checklist(items)
    failed = [item["label"] for item in checklist if not item["ok"]]
    notes = notes.strip()
    if approve and failed:
        raise _field_error("items", f"Há pontos não conformes («{failed[0]}»): reprove a OS.")
    if not approve and not (failed or notes):
        raise _field_error("notes", "Indique o que falhou.")

    QualityCheck.objects.create(
        service_order=order,
        result=QualityResult.APROVADO if approve else QualityResult.REPROVADO,
        items=checklist,
        road_test=road_test,
        notes=notes,
        inspector=actor,
    )
    if approve:
        order = transition_order(
            order=order,
            to=OrderStatus.CONCLUIDA,
            reason="Controlo de qualidade aprovado." + (f" {notes}" if notes else ""),
            mileage_out=mileage_out,
            actor=actor,
            request=request,
            _allowed=QUALITY_EXITS,
        )
    else:
        reason = "; ".join([*failed, notes] if notes else failed)
        order = transition_order(
            order=order,
            to=OrderStatus.EM_EXECUCAO,
            reason=f"Controlo de qualidade reprovado: {reason}",
            actor=actor,
            request=request,
            _allowed=QUALITY_EXITS,
        )
    audit(
        "service_order.quality_checked",
        request=request,
        entity=order,
        changes={"approved": approve, "failed": failed},
    )
    return order
