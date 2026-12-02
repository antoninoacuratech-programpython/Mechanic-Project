"""Regras de negócio dos diagnósticos (UC-06)."""

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Membership, Role
from apps.appointments import services as appointment_services
from apps.appointments.models import AppointmentStatus
from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.customers.services import ensure_customer_active
from apps.files import services as file_services
from apps.mechanics.models import Mechanic
from apps.tenants.models import Tenant
from apps.vehicles.models import MileageSource
from apps.vehicles.services import record_mileage
from apps.workshops.selectors import accessible_workshop_ids

from . import selectors
from .models import (
    DEFAULT_TEMPLATE_ITEMS,
    DEFAULT_TEMPLATE_NAME,
    Diagnostic,
    DiagnosticFinding,
    DiagnosticPhoto,
    DiagnosticStatus,
    DiagnosticSymptom,
    InspectionItem,
    InspectionResult,
    InspectionTemplate,
)

MAX_PHOTOS = 20
# Estados do agendamento a partir dos quais se pode abrir um diagnóstico.
_APPOINTMENT_OPEN = (
    AppointmentStatus.AGENDADO,
    AppointmentStatus.CONFIRMADO,
    AppointmentStatus.EM_ATENDIMENTO,
)


def _field_error(field: str, message: str) -> serializers.ValidationError:
    return serializers.ValidationError({field: [message]})


# --- Checklists --------------------------------------------------------------------


def ensure_default_template(tenant: Tenant) -> InspectionTemplate:
    """Idempotente: cria a checklist "Inspecção geral" se a empresa não tiver nenhuma."""
    existing = InspectionTemplate.objects.filter(tenant=tenant).first()
    if existing:
        return existing
    template = InspectionTemplate.objects.create(tenant=tenant, name=DEFAULT_TEMPLATE_NAME)
    _replace_items(template, [{"group": g, "label": label} for g, label in DEFAULT_TEMPLATE_ITEMS])
    return template


def _replace_items(template: InspectionTemplate, items: list[dict]) -> None:
    """Substitui os itens. Itens já usados em diagnósticos não se apagam: mantêm-se
    no histórico; a checklist passa a usar os novos."""
    if template.items.filter(results__isnull=False).exists():
        raise DomainError(
            "Esta checklist já foi usada em diagnósticos: crie uma nova em vez de a alterar.",
            code="TEMPLATE_IN_USE",
        )
    template.items.all().delete()
    InspectionItem.objects.bulk_create(
        [
            InspectionItem(
                tenant=template.tenant,
                template=template,
                group=item["group"].strip(),
                label=item["label"].strip(),
                position=index,
            )
            for index, item in enumerate(items)
        ]
    )


@transaction.atomic
def create_template(*, tenant: Tenant, name: str, items: list[dict], request=None):
    template = InspectionTemplate.objects.create(tenant=tenant, name=name.strip())
    _replace_items(template, items)
    audit("inspection_template.created", request=request, tenant=tenant, entity=template)
    return template


@transaction.atomic
def update_template(*, template: InspectionTemplate, request=None, **data):
    if "name" in data:
        template.name = data["name"].strip()
    if "is_active" in data:
        template.is_active = data["is_active"]
    template.save()
    if "items" in data:
        _replace_items(template, data["items"])
    audit("inspection_template.changed", request=request, tenant=template.tenant, entity=template)
    return template


# --- Criação -----------------------------------------------------------------------


def _own_mechanic(membership: Membership) -> Mechanic:
    mechanic = Mechanic.objects.filter(
        tenant=membership.tenant, user_id=membership.user_id, is_active=True
    ).first()
    if mechanic is None:
        raise DomainError(
            "O seu utilizador não tem perfil de mecânico activo. Peça à gestão para o criar.",
            code="MECHANIC_PROFILE_REQUIRED",
        )
    return mechanic


def _fill_from_appointment(values: dict) -> None:
    appointment = values.get("appointment")
    if appointment is None:
        return
    if appointment.status not in _APPOINTMENT_OPEN:
        raise _field_error("appointment", "O agendamento já está fechado.")
    if hasattr(appointment, "diagnostic"):
        raise DomainError(
            "Este agendamento já tem um diagnóstico.", code="APPOINTMENT_ALREADY_DIAGNOSED"
        )
    for field in ("workshop", "customer", "vehicle"):
        given = values.get(field)
        if given is not None and given != getattr(appointment, field):
            raise _field_error(field, "Não corresponde ao agendamento.")
        values[field] = getattr(appointment, field)
    if values.get("performed_by") is None and appointment.assigned_mechanic_id:
        values["performed_by"] = appointment.assigned_mechanic


def _validate(membership: Membership, values: dict) -> None:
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
    mechanic = values.get("performed_by")
    if mechanic is not None:
        if mechanic.workshop_id != workshop.id:
            raise _field_error("performed_by", "O técnico não trabalha nesta oficina.")
        if not mechanic.is_active:
            raise DomainError("O mecânico está desactivado.", code="MECHANIC_INACTIVE")


@transaction.atomic
def create_diagnostic(
    *,
    membership: Membership,
    mileage_in: int,
    customer_complaint: str,
    symptoms: list[str] | None = None,
    mileage_override_reason: str = "",
    actor=None,
    request=None,
    **data,
) -> Diagnostic:
    values = {
        key: data.get(key)
        for key in ("workshop", "customer", "vehicle", "appointment", "performed_by", "template")
    }
    _fill_from_appointment(values)
    if membership.role == Role.MECHANIC:
        # O mecânico regista sempre em seu nome.
        values["performed_by"] = _own_mechanic(membership)
    _validate(membership, values)
    if values["template"] is None:
        values["template"] = selectors.default_template(membership.tenant)

    diagnostic = Diagnostic.objects.create(
        tenant=membership.tenant,
        mileage_in=mileage_in,
        customer_complaint=customer_complaint.strip(),
        created_by=actor,
        **values,
    )
    # Quilometragem de entrada fica no histórico do veículo (RF-DIA-01, RF-VEH-05).
    record_mileage(
        vehicle=diagnostic.vehicle,
        value=mileage_in,
        source=MileageSource.DIAGNOSTIC,
        source_id=diagnostic.id,
        override_reason=mileage_override_reason,
        actor=actor,
        request=request,
    )
    _replace_symptoms(diagnostic, symptoms or [])
    appointment = values["appointment"]
    if appointment is not None and appointment.status != AppointmentStatus.EM_ATENDIMENTO:
        appointment_services.transition(
            appointment=appointment, to=AppointmentStatus.EM_ATENDIMENTO, request=request
        )
    audit("diagnostic.created", request=request, tenant=diagnostic.tenant, entity=diagnostic)
    return diagnostic


# --- Edição ------------------------------------------------------------------------


def _ensure_open(diagnostic: Diagnostic) -> None:
    if diagnostic.status != DiagnosticStatus.EM_CURSO:
        raise DomainError(
            "O diagnóstico está concluído. Reabra-o para alterar.", code="DIAGNOSTIC_LOCKED"
        )


def _replace_symptoms(diagnostic: Diagnostic, symptoms: list[str]) -> None:
    diagnostic.symptoms.all().delete()
    DiagnosticSymptom.objects.bulk_create(
        [
            DiagnosticSymptom(
                tenant=diagnostic.tenant,
                diagnostic=diagnostic,
                description=text.strip(),
                position=i,
            )
            for i, text in enumerate(s for s in symptoms if s.strip())
        ]
    )


def _replace_findings(diagnostic: Diagnostic, findings: list[dict]) -> None:
    diagnostic.findings.all().delete()
    DiagnosticFinding.objects.bulk_create(
        [
            DiagnosticFinding(
                tenant=diagnostic.tenant,
                diagnostic=diagnostic,
                description=item["description"].strip(),
                severity=item["severity"],
                is_future_recommendation=item.get("is_future_recommendation", False),
                position=i,
            )
            for i, item in enumerate(findings)
        ]
    )


def _replace_results(diagnostic: Diagnostic, results: list[dict]) -> None:
    allowed = (
        set(diagnostic.template.items.values_list("id", flat=True))
        if diagnostic.template
        else set()
    )
    ids = [item["item"].id for item in results]
    if len(set(ids)) != len(ids):
        raise _field_error("results", "Item da checklist repetido.")
    if not set(ids) <= allowed:
        raise _field_error("results", "Item que não pertence à checklist deste diagnóstico.")
    diagnostic.results.all().delete()
    InspectionResult.objects.bulk_create(
        [
            InspectionResult(
                tenant=diagnostic.tenant,
                diagnostic=diagnostic,
                item=item["item"],
                condition=item["condition"],
                note=item.get("note", "").strip(),
            )
            for item in results
        ]
    )


_TEXT_FIELDS = ("customer_complaint", "technical_diagnosis", "recommendations")


@transaction.atomic
def update_diagnostic(
    *, diagnostic: Diagnostic, membership: Membership, request=None, **data
) -> Diagnostic:
    _ensure_open(diagnostic)
    changed = []
    for field in _TEXT_FIELDS:
        if field in data and data[field].strip() != getattr(diagnostic, field):
            setattr(diagnostic, field, data[field].strip())
            changed.append(field)
    if "performed_by" in data and membership.role != Role.MECHANIC:
        mechanic = data["performed_by"]
        if mechanic is not None and (
            mechanic.workshop_id != diagnostic.workshop_id or not mechanic.is_active
        ):
            raise _field_error("performed_by", "O técnico tem de estar activo nesta oficina.")
        if mechanic != diagnostic.performed_by:
            diagnostic.performed_by = mechanic
            changed.append("performed_by")
    diagnostic.save()
    for key, replace in (
        ("symptoms", _replace_symptoms),
        ("findings", _replace_findings),
        ("results", _replace_results),
    ):
        if key in data:
            replace(diagnostic, data[key])
            changed.append(key)
    if changed:
        audit(
            "diagnostic.changed",
            request=request,
            tenant=diagnostic.tenant,
            entity=diagnostic,
            changes={"fields": changed},
        )
    return diagnostic


def conclude(*, diagnostic: Diagnostic, request=None) -> Diagnostic:
    _ensure_open(diagnostic)
    if not diagnostic.technical_diagnosis.strip():
        raise _field_error(
            "technical_diagnosis", "Escreva o diagnóstico técnico antes de concluir."
        )
    diagnostic.status = DiagnosticStatus.CONCLUIDO
    diagnostic.completed_at = timezone.now()
    diagnostic.save(update_fields=["status", "completed_at", "updated_at"])
    audit("diagnostic.concluded", request=request, tenant=diagnostic.tenant, entity=diagnostic)
    return diagnostic


def reopen(*, diagnostic: Diagnostic, request=None) -> Diagnostic:
    if diagnostic.status != DiagnosticStatus.CONCLUIDO:
        raise DomainError("O diagnóstico já está em curso.", code="INVALID_TRANSITION")
    diagnostic.status = DiagnosticStatus.EM_CURSO
    diagnostic.completed_at = None
    diagnostic.save(update_fields=["status", "completed_at", "updated_at"])
    audit("diagnostic.reopened", request=request, tenant=diagnostic.tenant, entity=diagnostic)
    return diagnostic


# --- Fotografias (RF-DIA-04) -------------------------------------------------------


@transaction.atomic
def add_photo(*, diagnostic: Diagnostic, upload, caption="", actor=None, request=None):
    _ensure_open(diagnostic)
    if diagnostic.photos.count() >= MAX_PHOTOS:
        raise DomainError(
            f"Máximo de {MAX_PHOTOS} fotografias por diagnóstico.", code="PHOTO_LIMIT_REACHED"
        )
    stored = file_services.store_file(
        tenant=diagnostic.tenant, module="diagnostics", upload=upload, actor=actor
    )
    photo = DiagnosticPhoto.objects.create(
        tenant=diagnostic.tenant, diagnostic=diagnostic, file=stored, caption=caption.strip()
    )
    audit("diagnostic.photo_added", request=request, tenant=diagnostic.tenant, entity=photo)
    return photo


def remove_photo(*, photo: DiagnosticPhoto, request=None) -> None:
    _ensure_open(photo.diagnostic)
    audit("diagnostic.photo_removed", request=request, tenant=photo.tenant, entity=photo)
    stored = photo.file
    photo.delete()
    file_services.delete_file(stored)
