"""Operações de escrita sobre oficinas e acessos."""

from collections.abc import Iterable

from django.db import IntegrityError, transaction

from apps.accounts.models import Membership
from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.subscriptions.models import LimitKey
from apps.subscriptions.services import ensure_within_limit
from apps.tenants.models import Tenant

from .models import Workshop, WorkshopAccess

_EDITABLE_FIELDS = (
    "name",
    "code",
    "address",
    "province",
    "municipality",
    "phone",
    "email",
    "is_headquarters",
)


def _ensure_code_available(tenant: Tenant, code: str, exclude_id=None) -> None:
    queryset = Workshop.objects.filter(tenant=tenant, code=code)
    if exclude_id:
        queryset = queryset.exclude(id=exclude_id)
    if queryset.exists():
        raise DomainError(
            "Já existe uma oficina com este código.",
            code="WORKSHOP_CODE_EXISTS",
            details={"code": code},
        )


def _clear_other_headquarters(tenant: Tenant, keep_id) -> None:
    Workshop.objects.filter(tenant=tenant, is_headquarters=True).exclude(id=keep_id).update(
        is_headquarters=False
    )


def _save(workshop: Workshop) -> Workshop:
    try:
        with transaction.atomic():
            if workshop.is_headquarters:
                # Só pode existir uma sede: a nova substitui a anterior.
                _clear_other_headquarters(workshop.tenant, workshop.id)
            workshop.full_clean()
            workshop.save()
    except IntegrityError as exc:  # corrida entre pedidos simultâneos
        raise DomainError(
            "Conflito ao gravar a oficina. Tente novamente.", code="WORKSHOP_CONFLICT"
        ) from exc
    return workshop


def create_workshop(*, tenant: Tenant, request=None, **data) -> Workshop:
    data = {key: value for key, value in data.items() if key in _EDITABLE_FIELDS}
    data["code"] = data["code"].strip().upper()
    ensure_within_limit(tenant=tenant, key=LimitKey.WORKSHOPS)
    _ensure_code_available(tenant, data["code"])
    workshop = Workshop(tenant=tenant, **data)
    # A primeira oficina da empresa é a sede.
    if not Workshop.objects.filter(tenant=tenant).exists():
        workshop.is_headquarters = True
    _save(workshop)
    audit(
        "workshop.created",
        request=request,
        tenant=tenant,
        entity=workshop,
        changes={"code": workshop.code, "name": workshop.name},
    )
    return workshop


def update_workshop(*, workshop: Workshop, request=None, **data) -> Workshop:
    changes = {}
    for key, value in data.items():
        if key not in _EDITABLE_FIELDS:
            continue
        if key == "code":
            value = value.strip().upper()
            _ensure_code_available(workshop.tenant, value, exclude_id=workshop.id)
        if getattr(workshop, key) != value:
            changes[key] = {"from": getattr(workshop, key), "to": value}
        setattr(workshop, key, value)
    _save(workshop)
    if changes:
        audit(
            "workshop.changed",
            request=request,
            tenant=workshop.tenant,
            entity=workshop,
            changes=changes,
        )
    return workshop


def set_workshop_active(*, workshop: Workshop, active: bool, request=None) -> Workshop:
    if not active and workshop.is_headquarters:
        raise DomainError(
            "Não é possível desactivar a sede. Defina outra oficina como sede primeiro.",
            code="HEADQUARTERS_CANNOT_BE_DEACTIVATED",
        )
    if active and not workshop.is_active:
        # Reactivar volta a contar para o limite do plano.
        ensure_within_limit(tenant=workshop.tenant, key=LimitKey.WORKSHOPS)
    workshop.is_active = active
    workshop.save(update_fields=["is_active", "updated_at"])
    audit(
        "workshop.activated" if active else "workshop.deactivated",
        request=request,
        tenant=workshop.tenant,
        entity=workshop,
    )
    return workshop


@transaction.atomic
def set_workshop_access(
    *, membership: Membership, workshops: Iterable[Workshop], request=None
) -> None:
    """Define as oficinas acessíveis de uma membership (substitui as anteriores)."""
    workshops = list(workshops)
    if any(w.tenant_id != membership.tenant_id for w in workshops):
        # Nunca deve acontecer via API (campos com âmbito de empresa); defesa em profundidade.
        raise DomainError(
            "Oficina de outra empresa.", code="CROSS_TENANT_REFERENCE", status_code=400
        )
    WorkshopAccess.objects.filter(membership=membership).delete()
    WorkshopAccess.objects.bulk_create(
        [
            WorkshopAccess(tenant_id=membership.tenant_id, membership=membership, workshop=w)
            for w in workshops
        ]
    )
    audit(
        "member.workshops_changed",
        request=request,
        tenant=membership.tenant,
        entity=membership,
        changes={"workshops": [str(w.pk) for w in workshops]},
    )


# --- Numeração de documentos (ADR-0009) --------------------------------------------


def next_document_number(*, workshop: Workshop, doc_type: str, prefix: str = "") -> str:
    """Próximo número `<PREFIXO><CÓDIGO>-<ANO>-<NNNNNN>` (ex.: `TAL-2026-000123`).

    Tem de correr dentro de uma transacção: a linha do contador fica bloqueada
    até ao fim, e um rollback devolve o número (sem saltos).
    """
    from django.db import transaction
    from django.utils import timezone

    from .models import DocumentSequence

    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("next_document_number exige uma transacção (transaction.atomic).")
    year = timezone.localdate().year
    sequence, _ = DocumentSequence.objects.get_or_create(
        tenant=workshop.tenant, workshop=workshop, doc_type=doc_type, year=year
    )
    sequence = DocumentSequence.objects.select_for_update().get(pk=sequence.pk)
    sequence.last_value += 1
    sequence.save(update_fields=["last_value", "updated_at"])
    return f"{prefix}{workshop.code}-{year}-{sequence.last_value:06d}"
