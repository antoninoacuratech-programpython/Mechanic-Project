"""Regras de negócio dos agendamentos."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Membership
from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.customers.services import ensure_customer_active
from apps.mechanics import selectors as mechanic_selectors
from apps.workshops.selectors import accessible_workshop_ids

from . import selectors
from .models import EDITABLE_STATUSES, TRANSITIONS, Appointment, AppointmentStatus

MAX_DURATION = timedelta(hours=24)
_FIELDS = (
    "workshop",
    "customer",
    "vehicle",
    "service",
    "assigned_mechanic",
    "start_at",
    "end_at",
    "notes",
)


def _field_error(field: str, message: str) -> serializers.ValidationError:
    return serializers.ValidationError({field: [message]})


def _validate(membership: Membership, values: dict) -> None:
    """Coerência entre oficina, cliente, veículo, responsável e horário."""
    workshop = values["workshop"]
    if workshop.id not in accessible_workshop_ids(tenant=membership.tenant, membership=membership):
        raise _field_error("workshop", "Registo não encontrado.")
    if not workshop.is_active:
        raise DomainError("A oficina está desactivada.", code="WORKSHOP_INACTIVE")

    customer, vehicle = values["customer"], values["vehicle"]
    ensure_customer_active(customer)
    if vehicle.customer_id != customer.id:
        raise _field_error("vehicle", "O veículo não pertence a este cliente.")
    if not vehicle.is_active:
        raise DomainError("O veículo está desactivado.", code="VEHICLE_INACTIVE")

    mechanic = values.get("assigned_mechanic")
    if mechanic is not None:
        if mechanic.workshop_id != workshop.id:
            raise _field_error("assigned_mechanic", "O responsável não trabalha nesta oficina.")
        if not mechanic.is_active:
            raise DomainError("O mecânico está desactivado.", code="MECHANIC_INACTIVE")

    start, end = values["start_at"], values["end_at"]
    if end <= start:
        raise _field_error("end_at", "O fim tem de ser depois do início.")
    if end - start > MAX_DURATION:
        raise _field_error("end_at", "Um agendamento não pode durar mais de 24 horas.")


def _conflicts(values: dict, exclude_id=None) -> list[dict]:
    """Avisos de agenda do responsável (RF-APP-04): sobreposição, ausência, fora do horário."""
    mechanic = values.get("assigned_mechanic")
    if mechanic is None:
        return []
    start, end = values["start_at"], values["end_at"]
    conflicts = [
        {
            "type": "OVERLAP",
            "appointment_id": str(other.id),
            "vehicle": other.vehicle.plate,
            "start_at": other.start_at.isoformat(),
            "end_at": other.end_at.isoformat(),
        }
        for other in selectors.overlapping_appointments(mechanic, start, end, exclude_id)
    ]
    for issue in mechanic_selectors.availability_issues(mechanic, start, end):
        if issue != mechanic_selectors.INACTIVE:
            conflicts.append({"type": issue})
    return conflicts


def _ensure_no_conflicts(values: dict, confirm: bool, exclude_id=None) -> None:
    if confirm:
        return
    conflicts = _conflicts(values, exclude_id)
    if conflicts:
        raise DomainError(
            "O responsável tem conflitos de agenda neste horário. "
            "Confirme para agendar mesmo assim.",
            code="APPOINTMENT_CONFLICTS",
            details={"conflicts": conflicts},
        )


@transaction.atomic
def create_appointment(
    *, membership: Membership, actor=None, confirm_conflicts=False, request=None, **data
) -> Appointment:
    values = {key: value for key, value in data.items() if key in _FIELDS}
    values["service"] = values["service"].strip()
    _validate(membership, values)
    _ensure_no_conflicts(values, confirm_conflicts)
    appointment = Appointment.objects.create(tenant=membership.tenant, created_by=actor, **values)
    audit("appointment.created", request=request, tenant=membership.tenant, entity=appointment)
    return appointment


@transaction.atomic
def update_appointment(
    *,
    appointment: Appointment,
    membership: Membership,
    confirm_conflicts=False,
    request=None,
    **data,
) -> Appointment:
    if appointment.status not in EDITABLE_STATUSES:
        raise DomainError(
            "Só se alteram agendamentos que ainda não começaram.", code="APPOINTMENT_LOCKED"
        )
    changes = {key: value for key, value in data.items() if key in _FIELDS}
    if "service" in changes:
        changes["service"] = changes["service"].strip()
    values = {key: getattr(appointment, key) for key in _FIELDS} | changes
    _validate(membership, values)
    # Só volta a avisar se mudou algo que afecta a agenda do responsável.
    if {"assigned_mechanic", "start_at", "end_at"} & changes.keys():
        _ensure_no_conflicts(values, confirm_conflicts, exclude_id=appointment.id)
    changed = sorted(k for k, v in changes.items() if getattr(appointment, k) != v)
    for key, value in changes.items():
        setattr(appointment, key, value)
    appointment.save()
    if changed:
        audit(
            "appointment.changed",
            request=request,
            tenant=appointment.tenant,
            entity=appointment,
            changes={"fields": changed},
        )
    return appointment


def transition(*, appointment: Appointment, to: str, reason: str = "", request=None) -> Appointment:
    """Muda o estado segundo §5.3. Cancelar exige motivo; "não compareceu" só após o início."""
    current = appointment.status
    if to not in TRANSITIONS[current]:
        raise DomainError(
            f"Não é possível passar de "
            f"{AppointmentStatus(current).label} a {AppointmentStatus(to).label}.",
            code="INVALID_TRANSITION",
            details={"from": current, "to": to},
        )
    reason = reason.strip()
    if to == AppointmentStatus.CANCELADO and not reason:
        raise _field_error("reason", "Indique o motivo do cancelamento.")
    if to == AppointmentStatus.NAO_COMPARECEU and timezone.now() < appointment.start_at:
        raise DomainError(
            "Só pode marcar falta depois da hora marcada.", code="APPOINTMENT_NOT_STARTED"
        )
    appointment.status = to
    if to == AppointmentStatus.CANCELADO:
        appointment.cancel_reason = reason
    appointment.save(update_fields=["status", "cancel_reason", "updated_at"])
    audit(
        "appointment.status_changed",
        request=request,
        tenant=appointment.tenant,
        entity=appointment,
        changes={"from": current, "to": to, **({"reason": reason} if reason else {})},
    )
    return appointment
