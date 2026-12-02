"""Regras de negócio: catálogo, orçamentos, OS e tarefas (RF-SOR; 02 §5.1–5.2).

Princípios:
- totais calculados só aqui, com Decimal e arredondamento por linha (ADR-0008);
- cada linha guarda o snapshot de descrição, preço e taxa (RF-SOR-13);
- as linhas da OS só vêm de orçamentos aprovados: trabalho adicional exige nova
  aprovação do cliente (RF-SOR-11);
- cada mudança de estado da OS fica no histórico (RF-SOR-08) e na auditoria.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers, status

from apps.accounts.models import Membership, Role
from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.money import ZERO, line_amounts, money
from apps.customers.services import ensure_customer_active
from apps.inventory import services as inventory
from apps.inventory.models import MovementType, ReferenceType, StockMovement
from apps.subscriptions.models import LimitKey
from apps.subscriptions.services import ensure_within_limit
from apps.tenants.models import Tenant
from apps.vehicles.models import MileageSource
from apps.vehicles.services import record_mileage
from apps.workshops.selectors import accessible_workshop_ids
from apps.workshops.services import next_document_number

from .models import (
    ItemType,
    OrderStatus,
    Quote,
    QuoteItem,
    QuoteStatus,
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


# --- Catálogo (RF-SOR-01) ----------------------------------------------------------


def save_category(*, tenant: Tenant, name: str, category: ServiceCategory | None = None):
    category = category or ServiceCategory(tenant=tenant)
    category.name = name.strip()
    try:
        with transaction.atomic():
            category.save()
    except IntegrityError as exc:
        raise DomainError("Já existe uma categoria com este nome.", code="CATEGORY_EXISTS") from exc
    return category


_CATALOG_FIELDS = ("category", "code", "name", "default_price", "estimated_hours", "is_active")


def save_catalog_item(
    *, tenant: Tenant, item: ServiceCatalogItem | None = None, request=None, **data
):
    item = item or ServiceCatalogItem(tenant=tenant)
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
    audit("catalog_item.saved", request=request, tenant=tenant, entity=item)
    return item


# --- Validações comuns ------------------------------------------------------------


def _validate_parties(membership: Membership, values: dict) -> None:
    for field in ("workshop", "customer", "vehicle"):
        if values.get(field) is None:
            raise _field_error(field, "Campo obrigatório.")
    workshop = values["workshop"]
    if workshop.id not in accessible_workshop_ids(tenant=membership.tenant, membership=membership):
        raise _field_error("workshop", "Registo não encontrado.")
    if not workshop.is_active:
        raise DomainError("A oficina está desactivada.", code="WORKSHOP_INACTIVE")
    ensure_customer_active(values["customer"])
    vehicle = values["vehicle"]
    if vehicle.customer_id != values["customer"].id:
        raise _field_error("vehicle", "O veículo não pertence a este cliente.")
    if not vehicle.is_active:
        raise DomainError("O veículo está desactivado.", code="VEHICLE_INACTIVE")


def _fill(values: dict, source) -> None:
    """Preenche oficina/cliente/veículo a partir de um documento de origem; recusa
    valores enviados que não correspondam."""
    for field in ("workshop", "customer", "vehicle"):
        given = values.get(field)
        if given is not None and given != getattr(source, field):
            raise _field_error(field, "Não corresponde ao documento de origem.")
        values[field] = getattr(source, field)


def _default_vat(tenant: Tenant) -> Decimal:
    rate = tenant.settings.default_vat_rate
    if rate is None:
        raise DomainError(
            "Configure a taxa de IVA em Empresa → Configurações antes de criar orçamentos.",
            code="VAT_RATE_NOT_CONFIGURED",
        )
    return rate


# --- Linhas e totais (ADR-0008) ----------------------------------------------------


def _build_lines(tenant: Tenant, items: list[dict]) -> list[dict]:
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
            default_vat = default_vat if default_vat is not None else _default_vat(tenant)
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


# --- Ordens de serviço: estados (02 §5.1) ------------------------------------------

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
    OrderStatus.CONTROLO_QUALIDADE: frozenset({OrderStatus.EM_EXECUCAO, OrderStatus.CONCLUIDA}),
    OrderStatus.CONCLUIDA: frozenset({OrderStatus.ENTREGUE}),
    OrderStatus.ENTREGUE: frozenset(),
    OrderStatus.CANCELADA: frozenset(),
}

# Permissão exigida por estado de destino (tabela de 02 §5.1).
TRANSITION_PERMISSION = {
    OrderStatus.EM_DIAGNOSTICO: "service_orders.manage",
    OrderStatus.EM_EXECUCAO: "service_orders.execute",
    OrderStatus.AGUARDANDO_PECAS: "service_orders.execute",
    OrderStatus.CONTROLO_QUALIDADE: "service_orders.execute",
    OrderStatus.CONCLUIDA: "service_orders.execute",
    OrderStatus.ENTREGUE: "service_orders.deliver",
    OrderStatus.CANCELADA: "service_orders.cancel",
}


def _set_status(order: ServiceOrder, to: str, *, actor=None, reason="", request=None) -> None:
    previous = order.status
    order.status = to
    order.save()
    ServiceOrderStatusHistory.objects.create(
        tenant=order.tenant,
        service_order=order,
        from_status=previous,
        to_status=to,
        changed_by=actor,
        reason=reason,
    )
    audit(
        "service_order.status_changed",
        request=request,
        tenant=order.tenant,
        entity=order,
        changes={"from": previous, "to": to, **({"reason": reason} if reason else {})},
    )


def _ensure_open_order(order: ServiceOrder) -> None:
    if order.status in CLOSED_ORDER:
        raise DomainError(f"A OS está {order.get_status_display().lower()}.", code="ORDER_CLOSED")


@transaction.atomic
def create_order(
    *,
    membership: Membership,
    actor=None,
    request=None,
    mileage_in: int | None = None,
    mileage_override_reason: str = "",
    **data,
) -> ServiceOrder:
    """Abre uma OS (RF-SOR-05/06). Com `diagnostic`, os dados e a quilometragem vêm dele."""
    tenant = membership.tenant
    ensure_within_limit(tenant=tenant, key=LimitKey.ORDERS_MONTH)
    values = {key: data.get(key) for key in ("workshop", "customer", "vehicle")}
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
    _validate_parties(membership, values)
    responsible = data.get("responsible")
    if responsible is not None and responsible.workshop_id != values["workshop"].id:
        raise _field_error("responsible", "O responsável não trabalha nesta oficina.")

    order = ServiceOrder.objects.create(
        tenant=tenant,
        number=next_document_number(workshop=values["workshop"], doc_type="OS"),
        diagnostic=diagnostic,
        mileage_in=mileage_in,
        priority=data.get("priority") or "NORMAL",
        promised_at=data.get("promised_at"),
        responsible=responsible,
        customer_notes=(data.get("customer_notes") or "").strip(),
        internal_notes=(data.get("internal_notes") or "").strip(),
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
        tenant=tenant, service_order=order, to_status=OrderStatus.ABERTA, changed_by=actor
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
    audit("service_order.created", request=request, tenant=tenant, entity=order)
    return order


_ORDER_EDITABLE = ("priority", "promised_at", "responsible", "customer_notes", "internal_notes")


def update_order(*, order: ServiceOrder, request=None, **data) -> ServiceOrder:
    _ensure_open_order(order)
    new_responsible = data.get("responsible")
    if new_responsible is not None and new_responsible.workshop_id != order.workshop_id:
        raise _field_error("responsible", "O responsável não trabalha nesta oficina.")
    changed = []
    for key in _ORDER_EDITABLE:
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
            tenant=order.tenant,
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
) -> ServiceOrder:
    order = ServiceOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
    if to not in MANUAL_TRANSITIONS[order.status]:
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
        order.delivered_at = timezone.now()
    if to == OrderStatus.CANCELADA:
        order.cancel_reason = reason
    _set_status(order, to, actor=actor, reason=reason, request=request)
    return order


@transaction.atomic
def reopen_order(*, order: ServiceOrder, reason: str, actor=None, request=None) -> ServiceOrder:
    """CONCLUIDA/ENTREGUE → EM_EXECUCAO (Gerente+, motivo obrigatório; 02 §5.1)."""
    if order.status not in (OrderStatus.CONCLUIDA, OrderStatus.ENTREGUE):
        raise DomainError("Só se reabrem OS concluídas ou entregues.", code="INVALID_TRANSITION")
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo da reabertura.")
    order.completed_at = None
    order.delivered_at = None
    _set_status(order, OrderStatus.EM_EXECUCAO, actor=actor, reason=reason.strip(), request=request)
    return order


# --- Peças da OS e stock (RF-SOR-10) -----------------------------------------------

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
        for item in ServiceOrderItem.objects.select_for_update(of=("self",))
        .select_related("part")
        .filter(service_order=order, id__in=ids)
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
        tenant=order.tenant,
        entity=order,
        changes={
            "lines": [
                {"item": str(line["item"]), "quantity": str(line["quantity"])} for line in lines
            ]
        },
    )


@transaction.atomic
def issue_parts(*, order: ServiceOrder, lines: list[dict], actor=None, request=None):
    """Baixa de stock das peças aprovadas, na oficina da OS. Não se retira mais do
    que a quantidade aprovada: trabalho adicional exige novo orçamento (RF-SOR-11)."""
    order = (
        ServiceOrder.objects.select_for_update(of=("self",))
        .select_related("workshop")
        .get(pk=order.pk)
    )
    for item, quantity in _locked_part_lines(order, lines):
        remaining = item.quantity - item.issued_quantity
        if quantity > remaining:
            raise DomainError(
                f"«{item.description}»: só faltam aplicar {_qty(remaining)} "
                f"de {_qty(item.quantity)}.",
                code="PART_QUANTITY_EXCEEDED",
                details={"item": str(item.id), "remaining": str(remaining)},
            )
        inventory.issue_stock(
            part=item.part,
            workshop=order.workshop,
            quantity=quantity,
            reference_id=item.id,
            actor=actor,
        )
        item.issued_quantity += quantity
        item.save(update_fields=["issued_quantity", "updated_at"])
    _audit_parts("service_order.parts_issued", order, lines, request)
    return order


@transaction.atomic
def return_parts(
    *, order: ServiceOrder, lines: list[dict], reason: str = "", actor=None, request=None
):
    """Devolução ao stock de peças não aplicadas, ao custo a que saíram."""
    order = (
        ServiceOrder.objects.select_for_update(of=("self",))
        .select_related("workshop")
        .get(pk=order.pk)
    )
    for item, quantity in _locked_part_lines(order, lines):
        if quantity > item.issued_quantity:
            raise DomainError(
                f"«{item.description}»: só foram aplicadas {_qty(item.issued_quantity)}.",
                code="PART_QUANTITY_EXCEEDED",
                details={"item": str(item.id), "issued": str(item.issued_quantity)},
            )
        last_issue = (
            StockMovement.objects.filter(
                tenant=order.tenant,
                reference_type=ReferenceType.SERVICE_ORDER_ITEM,
                reference_id=item.id,
                movement_type=MovementType.SAIDA,
            )
            .order_by("-created_at")
            .first()
        )
        inventory.return_stock(
            part=item.part,
            workshop=order.workshop,
            quantity=quantity,
            unit_cost=last_issue.unit_cost if last_issue else item.part.average_cost,
            reference_id=item.id,
            reason=reason.strip() or f"Devolução da OS {order.number}",
            actor=actor,
        )
        item.issued_quantity -= quantity
        item.save(update_fields=["issued_quantity", "updated_at"])
    _audit_parts("service_order.parts_returned", order, lines, request)
    return order


def _recompute_order_totals(order: ServiceOrder) -> None:
    _apply_totals(order, order.items.all())
    order.save(update_fields=["subtotal", "discount_total", "tax_total", "total", "updated_at"])


def _copy_quote_items(quote: Quote, order: ServiceOrder) -> None:
    """Snapshot das linhas aprovadas para a OS (RF-SOR-13)."""
    start = order.items.count()  # uma consulta, não uma por linha
    ServiceOrderItem.objects.bulk_create(
        [
            ServiceOrderItem(
                tenant=order.tenant,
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


# --- Orçamentos (02 §5.2) ----------------------------------------------------------


def _ensure_editable_quote(quote: Quote) -> None:
    if quote.status not in (QuoteStatus.RASCUNHO, QuoteStatus.ENVIADO):
        raise DomainError(
            f"O orçamento está {quote.get_status_display().lower()} e não pode ser alterado.",
            code="QUOTE_LOCKED",
        )


def _replace_quote_items(quote: Quote, items: list[dict]) -> None:
    lines = _build_lines(quote.tenant, items)
    quote.items.all().delete()
    created = QuoteItem.objects.bulk_create(
        [QuoteItem(tenant=quote.tenant, quote=quote, **line) for line in lines]
    )
    _apply_totals(quote, created)
    quote.save()


@transaction.atomic
def create_quote(*, membership: Membership, actor=None, request=None, items=None, **data) -> Quote:
    tenant = membership.tenant
    values = {key: data.get(key) for key in ("workshop", "customer", "vehicle")}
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
    _validate_parties(membership, values)
    settings = tenant.settings
    validity = settings.quote_validity_days or DEFAULT_QUOTE_VALIDITY_DAYS
    quote = Quote.objects.create(
        tenant=tenant,
        number=next_document_number(workshop=values["workshop"], doc_type="ORC", prefix="ORC-"),
        diagnostic=diagnostic,
        service_order=order,
        valid_until=data.get("valid_until") or timezone.localdate() + timedelta(days=validity),
        notes=(data.get("notes") or "").strip(),
        created_by=actor,
        **values,
    )
    _replace_quote_items(quote, items or [])
    audit("quote.created", request=request, tenant=tenant, entity=quote)
    return quote


@transaction.atomic
def update_quote(*, quote: Quote, request=None, items=None, **data) -> Quote:
    """Editar um orçamento enviado cria uma nova revisão e volta a rascunho (02 §5.2)."""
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
        tenant=quote.tenant,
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


@transaction.atomic
def send_quote(*, quote: Quote, actor=None, request=None) -> Quote:
    if quote.status != QuoteStatus.RASCUNHO:
        raise DomainError("Só se enviam orçamentos em rascunho.", code="INVALID_TRANSITION")
    if not quote.items.exists():
        raise DomainError("O orçamento não tem linhas.", code="QUOTE_EMPTY")
    if quote.valid_until < timezone.localdate():
        raise _field_error("valid_until", "A validade já passou.")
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
    audit("quote.sent", request=request, tenant=quote.tenant, entity=quote)
    return quote


def decide_quote(
    *,
    quote: Quote,
    approve: bool,
    channel: str,
    decided_by_name: str = "",
    reason: str = "",
    actor=None,
    request=None,
) -> Quote:
    """Regista a decisão do cliente (RF-SOR-04): quem, quando e por que canal."""
    if quote.status != QuoteStatus.ENVIADO:
        raise DomainError("Só se decidem orçamentos enviados.", code="INVALID_TRANSITION")
    # Fora da transacção: a marcação "Expirado" tem de ficar gravada mesmo com o erro.
    _expire_if_overdue(quote)
    if not approve and not reason.strip():
        raise _field_error("reason", "Indique o motivo da rejeição.")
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
            if order.status == OrderStatus.AGUARDANDO_APROVACAO:
                channel_label = quote.get_decision_channel_display()
                _set_status(
                    order,
                    OrderStatus.APROVADA,
                    actor=actor,
                    request=request,
                    reason=f"Orçamento {quote.number} aprovado ({channel_label})",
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
        tenant=quote.tenant,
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
    membership: Membership,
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
        membership=membership,
        actor=actor,
        request=request,
        mileage_in=mileage_in,
        workshop=quote.workshop,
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


# --- Tarefas (RF-SOR-09) ------------------------------------------------------------

_TASK_ORDER_STATES = (
    OrderStatus.APROVADA,
    OrderStatus.EM_EXECUCAO,
    OrderStatus.AGUARDANDO_PECAS,
    OrderStatus.CONTROLO_QUALIDADE,
)


def _validate_mechanic(order: ServiceOrder, mechanic) -> None:
    if mechanic.workshop_id != order.workshop_id or not mechanic.is_active:
        raise _field_error("mechanic", "O mecânico tem de estar activo nesta oficina.")


def create_task(*, order: ServiceOrder, mechanic, title: str, request=None, **data):
    if order.status not in _TASK_ORDER_STATES:
        raise DomainError(
            "Só se atribuem tarefas a OS aprovadas ou em execução.", code="ORDER_NOT_APPROVED"
        )
    _validate_mechanic(order, mechanic)
    task = ServiceOrderTask.objects.create(
        tenant=order.tenant,
        service_order=order,
        mechanic=mechanic,
        title=title.strip(),
        service_item=data.get("service_item"),
        estimated_hours=data.get("estimated_hours"),
    )
    audit("task.created", request=request, tenant=order.tenant, entity=task)
    return task


def update_task(*, task: ServiceOrderTask, request=None, **data):
    if task.status == TaskStatus.CONCLUIDA:
        raise DomainError("A tarefa está concluída.", code="TASK_LOCKED")
    if "mechanic" in data and data["mechanic"] != task.mechanic:
        if task.status != TaskStatus.PENDENTE:
            raise DomainError("Só se reatribuem tarefas pendentes.", code="TASK_LOCKED")
        _validate_mechanic(task.service_order, data["mechanic"])
        task.mechanic = data["mechanic"]
    for key in ("title", "estimated_hours", "notes"):
        if key in data:
            setattr(task, key, data[key].strip() if isinstance(data[key], str) else data[key])
    task.save()
    audit("task.changed", request=request, tenant=task.tenant, entity=task)
    return task


def delete_task(*, task: ServiceOrderTask, request=None) -> None:
    if task.status != TaskStatus.PENDENTE or task.worked_seconds:
        raise DomainError(
            "Só se removem tarefas pendentes sem tempo registado.", code="TASK_LOCKED"
        )
    audit("task.deleted", request=request, tenant=task.tenant, entity=task)
    task.delete()


def _ensure_own_task(task: ServiceOrderTask, membership: Membership) -> None:
    if membership.role == Role.MECHANIC and task.mechanic.user_id != membership.user_id:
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
def work_on_task(*, task: ServiceOrderTask, action: str, membership: Membership, request=None):
    """start / pause / complete com contagem de tempo (UC-10)."""
    task = (
        ServiceOrderTask.objects.select_for_update(of=("self",))
        .select_related("service_order", "mechanic")
        .get(pk=task.pk)
    )
    _ensure_own_task(task, membership)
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
    audit(f"task.{action}", request=request, tenant=task.tenant, entity=task)
    return task


def worked_hours(task: ServiceOrderTask) -> Decimal:
    seconds = task.worked_seconds
    if task.running_since:
        seconds += int((timezone.now() - task.running_since).total_seconds())
    return money(Decimal(seconds) / Decimal(3600))


def order_worked_hours(order: ServiceOrder) -> Decimal:
    seconds = order.tasks.aggregate(total=Sum("worked_seconds"))["total"] or 0
    return money(Decimal(seconds) / Decimal(3600))
