"""Regras de negócio de mecânicos, especialidades, horário e ausências."""

import itertools

from django.db import IntegrityError, transaction
from rest_framework import serializers, status

from apps.accounts.models import Membership
from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.phone import InvalidPhone, normalize_phone
from apps.tenants.models import Tenant
from apps.workshops.models import Workshop
from apps.workshops.selectors import accessible_workshop_ids

from . import selectors
from .models import (
    DEFAULT_SPECIALTIES,
    Absence,
    Mechanic,
    MechanicSpecialty,
    Specialty,
    WorkSchedule,
)

_FIELDS = ("workshop", "user", "full_name", "phone", "employee_code", "hourly_cost", "notes")


# --- Especialidades -----------------------------------------------------------------


def ensure_default_specialties(tenant: Tenant) -> None:
    """Idempotente: cria as especialidades habituais que ainda não existam."""
    existing = {
        name.lower()
        for name in Specialty.objects.filter(tenant=tenant).values_list("name", flat=True)
    }
    Specialty.objects.bulk_create(
        [Specialty(tenant=tenant, name=n) for n in DEFAULT_SPECIALTIES if n.lower() not in existing]
    )


def _specialty_exists() -> DomainError:
    return DomainError("Já existe uma especialidade com este nome.", code="SPECIALTY_EXISTS")


def _ensure_specialty_name_free(tenant: Tenant, name: str, exclude_id=None) -> None:
    queryset = Specialty.objects.filter(tenant=tenant, name__iexact=name)
    if exclude_id:
        queryset = queryset.exclude(id=exclude_id)
    if queryset.exists():
        raise _specialty_exists()


def create_specialty(*, tenant: Tenant, name: str, request=None) -> Specialty:
    name = name.strip()
    _ensure_specialty_name_free(tenant, name)
    try:
        with transaction.atomic():
            specialty = Specialty.objects.create(tenant=tenant, name=name)
    except IntegrityError as exc:
        raise _specialty_exists() from exc
    audit("specialty.created", request=request, tenant=tenant, entity=specialty)
    return specialty


def update_specialty(*, specialty: Specialty, request=None, **data) -> Specialty:
    if "name" in data:
        data["name"] = data["name"].strip()
        _ensure_specialty_name_free(specialty.tenant, data["name"], exclude_id=specialty.id)
    for key in ("name", "is_active"):
        if key in data:
            setattr(specialty, key, data[key])
    specialty.save()
    audit("specialty.changed", request=request, tenant=specialty.tenant, entity=specialty)
    return specialty


# --- Mecânicos ----------------------------------------------------------------------


def _ensure_workshop_allowed(membership: Membership, workshop: Workshop) -> None:
    """A oficina tem de estar activa e ao alcance de quem regista (RF-WSH-04)."""
    allowed = accessible_workshop_ids(tenant=membership.tenant, membership=membership)
    if workshop.id not in allowed:
        raise serializers.ValidationError({"workshop": ["Registo não encontrado."]})
    if not workshop.is_active:
        raise DomainError("A oficina está desactivada.", code="WORKSHOP_INACTIVE")


def _ensure_user_linkable(tenant: Tenant, user) -> None:
    """Só Mecânicos e Chefes de oficina activos, sem outro perfil de mecânico."""
    if user is None:
        return
    if Mechanic.objects.filter(tenant=tenant, user=user).exists():
        raise DomainError(
            "Este utilizador já tem um perfil de mecânico.", code="MECHANIC_USER_LINKED"
        )
    if not selectors.linkable_memberships(tenant).filter(user=user).exists():
        raise serializers.ValidationError(
            {"user": ["O utilizador tem de ser Mecânico ou Chefe de oficina activo na empresa."]}
        )


def _clean(data: dict) -> dict:
    clean = {key: value for key, value in data.items() if key in _FIELDS}
    if "full_name" in clean:
        clean["full_name"] = clean["full_name"].strip()
    if "employee_code" in clean:
        clean["employee_code"] = clean["employee_code"].strip().upper()
    if "phone" in clean:
        try:
            clean["phone"] = normalize_phone(clean["phone"])
        except InvalidPhone as exc:
            raise serializers.ValidationError({"phone": [str(exc)]}) from exc
    return clean


def _ensure_code_free(tenant: Tenant, code: str, exclude_id=None) -> None:
    if not code:
        return
    queryset = Mechanic.objects.filter(tenant=tenant, employee_code=code)
    if exclude_id:
        queryset = queryset.exclude(id=exclude_id)
    if queryset.exists():
        raise DomainError(
            "Já existe um mecânico com este número de funcionário.", code="MECHANIC_CODE_EXISTS"
        )


def _save(mechanic: Mechanic) -> Mechanic:
    try:
        with transaction.atomic():
            mechanic.save()
    except IntegrityError as exc:
        raise DomainError(
            "Conflito com outro mecânico (utilizador ou número de funcionário).",
            code="MECHANIC_CONFLICT",
        ) from exc
    return mechanic


def _set_skills(mechanic: Mechanic, skills: list[dict]) -> None:
    specialties = [item["specialty"] for item in skills]
    if len({s.id for s in specialties}) != len(specialties):
        raise serializers.ValidationError({"specialties": ["Especialidade repetida."]})
    if any(not s.is_active for s in specialties):
        raise serializers.ValidationError({"specialties": ["Especialidade desactivada."]})
    MechanicSpecialty.objects.filter(mechanic=mechanic).delete()
    MechanicSpecialty.objects.bulk_create(
        [
            MechanicSpecialty(
                tenant=mechanic.tenant,
                mechanic=mechanic,
                specialty=item["specialty"],
                level=item["level"],
            )
            for item in skills
        ]
    )


@transaction.atomic
def create_mechanic(
    *, membership: Membership, specialties: list[dict] | None = None, request=None, **data
) -> Mechanic:
    tenant = membership.tenant
    clean = _clean(data)
    _ensure_workshop_allowed(membership, clean["workshop"])
    _ensure_user_linkable(tenant, clean.get("user"))
    _ensure_code_free(tenant, clean.get("employee_code", ""))
    mechanic = _save(Mechanic(tenant=tenant, **clean))
    _set_skills(mechanic, specialties or [])
    audit("mechanic.created", request=request, tenant=tenant, entity=mechanic)
    return mechanic


@transaction.atomic
def update_mechanic(
    *,
    mechanic: Mechanic,
    membership: Membership,
    specialties: list[dict] | None = None,
    request=None,
    **data,
) -> Mechanic:
    clean = _clean(data)
    if "workshop" in clean and clean["workshop"].id != mechanic.workshop_id:
        _ensure_workshop_allowed(membership, clean["workshop"])
    if "user" in clean and clean["user"] != mechanic.user:
        _ensure_user_linkable(mechanic.tenant, clean["user"])
    if "employee_code" in clean:
        _ensure_code_free(mechanic.tenant, clean["employee_code"], exclude_id=mechanic.id)
    changed = sorted(k for k, v in clean.items() if getattr(mechanic, k) != v)
    for key, value in clean.items():
        setattr(mechanic, key, value)
    _save(mechanic)
    if specialties is not None:
        _set_skills(mechanic, specialties)
        changed.append("specialties")
    if changed:
        audit(
            "mechanic.changed",
            request=request,
            tenant=mechanic.tenant,
            entity=mechanic,
            changes={"fields": changed},
        )
    return mechanic


def set_mechanic_active(*, mechanic: Mechanic, active: bool, request=None) -> Mechanic:
    """Mecânicos não se eliminam (histórico de trabalhos): desactivam-se."""
    mechanic.is_active = active
    mechanic.save(update_fields=["is_active", "updated_at"])
    audit(
        "mechanic.activated" if active else "mechanic.deactivated",
        request=request,
        tenant=mechanic.tenant,
        entity=mechanic,
    )
    return mechanic


# --- Horário semanal (RF-MEC-03) ----------------------------------------------------


def _bad_schedule(message: str, code: str, **details) -> DomainError:
    return DomainError(message, code=code, status_code=status.HTTP_400_BAD_REQUEST, details=details)


@transaction.atomic
def set_schedule(*, mechanic: Mechanic, slots: list[dict], request=None) -> list[WorkSchedule]:
    """Substitui o horário semanal completo. Períodos do mesmo dia não se sobrepõem."""
    ordered = sorted(slots, key=lambda s: (s["weekday"], s["start_time"]))
    for slot in ordered:
        if slot["end_time"] <= slot["start_time"]:
            raise _bad_schedule(
                "O fim de cada período tem de ser depois do início.",
                "SCHEDULE_INVALID",
                weekday=slot["weekday"],
            )
    for previous, current in itertools.pairwise(ordered):
        same_day = previous["weekday"] == current["weekday"]
        if same_day and current["start_time"] < previous["end_time"]:
            raise _bad_schedule(
                "Há períodos sobrepostos no mesmo dia.",
                "SCHEDULE_OVERLAP",
                weekday=current["weekday"],
            )
    WorkSchedule.objects.filter(mechanic=mechanic).delete()
    created = WorkSchedule.objects.bulk_create(
        [WorkSchedule(tenant=mechanic.tenant, mechanic=mechanic, **slot) for slot in ordered]
    )
    audit(
        "mechanic.schedule_changed",
        request=request,
        tenant=mechanic.tenant,
        entity=mechanic,
        changes={"slots": len(created)},
    )
    return created


# --- Ausências (RF-MEC-03) ----------------------------------------------------------


def add_absence(
    *, mechanic: Mechanic, start_at, end_at, reason: str = "", actor=None, request=None
) -> Absence:
    if not mechanic.is_active:
        raise DomainError("O mecânico está desactivado.", code="MECHANIC_INACTIVE")
    if end_at <= start_at:
        raise serializers.ValidationError({"end_at": ["O fim tem de ser depois do início."]})
    if selectors.overlapping_absences(mechanic, start_at, end_at).exists():
        raise DomainError("Já existe uma ausência registada neste período.", code="ABSENCE_OVERLAP")
    absence = Absence.objects.create(
        tenant=mechanic.tenant,
        mechanic=mechanic,
        start_at=start_at,
        end_at=end_at,
        reason=reason.strip(),
        created_by=actor,
    )
    audit("mechanic.absence_added", request=request, tenant=mechanic.tenant, entity=absence)
    return absence


def remove_absence(*, absence: Absence, request=None) -> None:
    audit("mechanic.absence_removed", request=request, tenant=absence.tenant, entity=absence)
    absence.delete()
