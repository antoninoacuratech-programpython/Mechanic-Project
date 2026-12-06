"""Regras de compras: fornecedores, pedidos de compra, aprovação e recepção."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers, status

from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.money import money
from apps.core.services import next_document_number
from apps.inventory import services as inventory
from apps.inventory.models import ReferenceType
from apps.service_orders.models import PartRequest, PartRequestStatus

from .models import (
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseStatus,
    Supplier,
)


def _field_error(field: str, message: str) -> serializers.ValidationError:
    return serializers.ValidationError({field: [message]})


def _qty(value: Decimal) -> str:
    return f"{Decimal(value).normalize():f}"


# --- Fornecedores --------------------------------------------------------------------

SUPPLIER_FIELDS = ("name", "nif", "phone", "email", "contact_name", "address", "notes", "is_active")


def save_supplier(*, supplier: Supplier | None = None, request=None, **data) -> Supplier:
    supplier = supplier or Supplier()
    for key in SUPPLIER_FIELDS:
        if key in data:
            value = data[key]
            setattr(supplier, key, value.strip() if isinstance(value, str) else value)
    if not supplier.name:
        raise _field_error("name", "Indique o nome do fornecedor.")
    try:
        with transaction.atomic():
            supplier.save()
    except IntegrityError as exc:
        raise DomainError(
            "Já existe um fornecedor com este NIF.", code="SUPPLIER_NIF_EXISTS"
        ) from exc
    audit("supplier.saved", request=request, entity=supplier)
    return supplier


# --- Pedidos de compra ---------------------------------------------------------------


def _ensure_status(order: PurchaseOrder, *allowed: str) -> None:
    if order.status not in allowed:
        raise DomainError(
            f"O pedido de compra está «{order.get_status_display()}».",
            code="INVALID_TRANSITION",
        )


def _locked(order: PurchaseOrder) -> PurchaseOrder:
    return PurchaseOrder.objects.select_for_update().get(pk=order.pk)


def _ensure_supplier_active(supplier: Supplier) -> None:
    if not supplier.is_active:
        raise _field_error("supplier", "Fornecedor inactivo.")


def _write_items(order: PurchaseOrder, items: list[dict], part_requests) -> None:
    """Substitui as linhas; os pedidos de peças sem stock ligam-se à linha da sua peça."""
    part_requests = list(part_requests)
    quantities: dict = {}
    costs: dict = {}
    parts: dict = {}
    for line in items:
        part = line["part"]
        parts[part.pk] = part
        quantities[part.pk] = quantities.get(part.pk, Decimal(0)) + Decimal(line["quantity"])
        if line.get("unit_cost") is not None:
            costs[part.pk] = line["unit_cost"]
    for part_request in part_requests:
        part = part_request.item.part
        if part.pk not in parts:
            # Peça pedida sem linha: entra com a quantidade em falta.
            parts[part.pk] = part
            quantities[part.pk] = part_request.quantity
    # Um rascunho pode começar vazio; só não se submete sem linhas (PURCHASE_EMPTY).
    for part in parts.values():
        if not part.is_active:
            raise _field_error("items", f"A peça {part.name} está inactiva.")

    PartRequest.objects.filter(purchase_item__purchase_order=order).update(purchase_item=None)
    order.items.all().delete()
    created = {}
    for part_id, part in parts.items():
        quantity = quantities[part_id]
        if quantity <= 0:
            raise _field_error("items", "As quantidades têm de ser positivas.")
        created[part_id] = PurchaseOrderItem.objects.create(
            purchase_order=order,
            part=part,
            quantity=quantity,
            unit_cost=money(costs.get(part_id, part.average_cost)),
        )
    for part_request in part_requests:
        part_request.purchase_item = created[part_request.item.part_id]
        part_request.save(update_fields=["purchase_item", "updated_at"])
    order.total = money(sum((i.quantity * i.unit_cost for i in created.values()), Decimal(0)))
    order.save(update_fields=["total", "updated_at"])


def _waiting_requests(ids) -> list[PartRequest]:
    ids = list(ids or [])
    if not ids:
        return []
    found = list(
        PartRequest.objects.select_for_update(of=("self",))
        .select_related("item__part")
        .filter(pk__in=ids)
    )
    if len(found) != len(set(ids)):
        raise _field_error("part_requests", "Pedido de peças não encontrado.")
    for part_request in found:
        if part_request.status != PartRequestStatus.SEM_STOCK:
            raise _field_error("part_requests", "Só se compram pedidos sem stock.")
        if part_request.purchase_item_id is not None:
            raise _field_error(
                "part_requests", "Há pedidos de peças já incluídos noutro pedido de compra."
            )
    return found


@transaction.atomic
def create_purchase_order(
    *,
    supplier: Supplier,
    items: list[dict] | None = None,
    part_requests=None,
    expected_date=None,
    notes: str = "",
    actor=None,
    request=None,
) -> PurchaseOrder:
    _ensure_supplier_active(supplier)
    waiting = _waiting_requests(part_requests)
    order = PurchaseOrder.objects.create(
        number=next_document_number(doc_type="PC", prefix="PC"),
        supplier=supplier,
        expected_date=expected_date,
        notes=notes.strip(),
        created_by=actor,
    )
    _write_items(order, items or [], waiting)
    audit("purchase_order.created", request=request, entity=order)
    return order


@transaction.atomic
def update_purchase_order(*, order: PurchaseOrder, request=None, **data) -> PurchaseOrder:
    order = _locked(order)
    _ensure_status(order, PurchaseStatus.RASCUNHO)
    if "supplier" in data:
        _ensure_supplier_active(data["supplier"])
        order.supplier = data["supplier"]
    if "expected_date" in data:
        order.expected_date = data["expected_date"]
    if "notes" in data:
        order.notes = data["notes"].strip()
    order.save()
    if "items" in data:
        linked = list(
            PartRequest.objects.select_related("item__part").filter(
                purchase_item__purchase_order=order
            )
        )
        # Pedidos de peças cuja peça saiu do pedido de compra deixam de estar ligados.
        kept = {line["part"].pk for line in data["items"]}
        _write_items(order, data["items"], [r for r in linked if r.item.part_id in kept])
    audit("purchase_order.updated", request=request, entity=order)
    return order


@transaction.atomic
def submit_purchase_order(*, order: PurchaseOrder, actor=None, request=None) -> PurchaseOrder:
    order = _locked(order)
    _ensure_status(order, PurchaseStatus.RASCUNHO)
    if not order.items.exists():
        raise DomainError("O pedido de compra não tem linhas.", code="PURCHASE_EMPTY")
    order.status = PurchaseStatus.PENDENTE
    order.submitted_by = actor
    order.submitted_at = timezone.now()
    order.save()
    audit("purchase_order.submitted", request=request, entity=order)
    return order


def _release_requests(order: PurchaseOrder) -> None:
    PartRequest.objects.filter(purchase_item__purchase_order=order).update(purchase_item=None)


@transaction.atomic
def decide_purchase_order(
    *, order: PurchaseOrder, approve: bool, note: str = "", actor=None, request=None
) -> PurchaseOrder:
    """A Direcção aprova; quem submeteu ou criou o pedido não o aprova (segregação)."""
    order = _locked(order)
    _ensure_status(order, PurchaseStatus.PENDENTE)
    if actor is not None and actor.pk in (order.submitted_by_id, order.created_by_id):
        raise DomainError(
            "Quem pede a compra não a pode aprovar.",
            code="SELF_APPROVAL_NOT_ALLOWED",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if not approve and not note.strip():
        raise _field_error("note", "Indique o motivo da rejeição.")
    order.status = PurchaseStatus.APROVADO if approve else PurchaseStatus.REJEITADO
    order.decided_by = actor
    order.decided_at = timezone.now()
    order.decision_note = note.strip()
    order.save()
    if not approve:
        _release_requests(order)
    audit(
        "purchase_order.approved" if approve else "purchase_order.rejected",
        request=request,
        entity=order,
        changes={"note": note.strip()},
    )
    return order


@transaction.atomic
def cancel_purchase_order(
    *, order: PurchaseOrder, reason: str, actor=None, request=None
) -> PurchaseOrder:
    order = _locked(order)
    _ensure_status(order, PurchaseStatus.RASCUNHO, PurchaseStatus.PENDENTE, PurchaseStatus.APROVADO)
    if not reason.strip():
        raise _field_error("reason", "Indique o motivo do cancelamento.")
    order.status = PurchaseStatus.CANCELADO
    order.decision_note = reason.strip()
    order.save()
    _release_requests(order)
    audit("purchase_order.cancelled", request=request, entity=order, changes={"reason": reason})
    return order


@transaction.atomic
def receive_goods(
    *,
    order: PurchaseOrder,
    lines: list[dict],
    supplier_document: str = "",
    notes: str = "",
    actor=None,
    request=None,
) -> GoodsReceipt:
    """Entrada em stock do que chegou; pode ser parcial. Depois tenta reservar os
    pedidos de peças que aguardavam esta compra."""
    order = _locked(order)
    _ensure_status(order, PurchaseStatus.APROVADO, PurchaseStatus.PARCIAL)
    ids = [line["item"] for line in lines]
    if not ids:
        raise _field_error("lines", "Indique o que foi recebido.")
    if len(set(ids)) != len(ids):
        raise _field_error("lines", "Linha repetida.")
    items = {
        item.pk: item
        for item in PurchaseOrderItem.objects.select_for_update()
        .select_related("part")
        .filter(purchase_order=order, pk__in=ids)
    }
    receipt = GoodsReceipt.objects.create(
        purchase_order=order,
        supplier_document=supplier_document.strip(),
        notes=notes.strip(),
        received_by=actor,
    )
    for line in lines:
        item = items.get(line["item"])
        if item is None:
            raise _field_error("lines", "Linha não encontrada neste pedido de compra.")
        quantity = Decimal(line["quantity"])
        missing = item.quantity - item.received_quantity
        if quantity <= 0:
            raise _field_error("lines", "As quantidades têm de ser positivas.")
        if quantity > missing:
            raise DomainError(
                f"{item.part.name}: faltam receber {_qty(missing)} de {_qty(item.quantity)}.",
                code="RECEIPT_QUANTITY_EXCEEDED",
                details={"item": str(item.pk), "missing": str(missing)},
            )
        unit_cost = money(
            line.get("unit_cost") if line.get("unit_cost") is not None else item.unit_cost
        )
        receipt_item = GoodsReceiptItem.objects.create(
            receipt=receipt, order_item=item, quantity=quantity, unit_cost=unit_cost
        )
        inventory.receive_stock(
            part=item.part,
            quantity=quantity,
            unit_cost=unit_cost,
            reason=f"Compra {order.number}"
            + (f" · {supplier_document.strip()}" if supplier_document.strip() else ""),
            actor=actor,
            reference_type=ReferenceType.GOODS_RECEIPT_ITEM,
            reference_id=receipt_item.pk,
        )
        item.received_quantity += quantity
        item.save(update_fields=["received_quantity", "updated_at"])

    complete = not any(i.received_quantity < i.quantity for i in order.items.all())
    order.status = PurchaseStatus.RECEBIDO if complete else PurchaseStatus.PARCIAL
    order.save(update_fields=["status", "updated_at"])
    audit(
        "purchase_order.received",
        request=request,
        entity=order,
        changes={"receipt": str(receipt.pk)},
    )
    _reserve_waiting(order, actor, request)
    return receipt


def _reserve_waiting(order: PurchaseOrder, actor, request) -> None:
    from apps.service_orders import services as so_services

    waiting = PartRequest.objects.filter(
        purchase_item__purchase_order=order, status=PartRequestStatus.SEM_STOCK
    ).order_by("created_at")
    for part_request in waiting:
        so_services.reserve_part_request(part_request=part_request, actor=actor, request=request)
