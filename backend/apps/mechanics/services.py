"""Regras de negócio de mecânicos, especialidades, horário e ausências."""

import itertools

from django.db import IntegrityError, transaction
from rest_framework import serializers, status

from apps.accounts.models import TECHNICAL_ROLES
from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.phone import InvalidPhone, normalize_phone

from . import selectors
from .models import (
    DEFAULT_SPECIALTIES,
    Absence,
    Mechanic,
    MechanicSpecialty,
    Specialty,
    WorkSchedule,
)

_FIELDS = ("user", "full_name", "phone", "employee_code", "hourly_cost", "notes")


# --- Especialidades -----------------------------------------------------------------


def ensure_default_specialties() -> None:
    """Idempotente: cria as especialidades habituais que ainda não existam."""
    existing = {name.lower() for name in Specialty.objects.values_list("name", flat=True)}
    Specialty.objects.bulk_create(
        [Specialty(name=n) for n in DEFAULT_SPECIALTIES if n.lower() not in existing]
    )


def _specialty_exists() -> DomainError:
    return DomainError("Já existe uma especialidade com este nome.", code="SPECIALTY_EXISTS")


def _ensure_specialty_name_free(name: str, exclude_id=None) -> None:
    queryset = Specialty.objects.filter(name__iexact=name)
    if exclude_id:
        queryset = queryset.exclude(id=exclude_id)
    if queryset.exists():
        raise _specialty_exists()


def create_specialty(*, name: str, request=None) -> Specialty:
    name = name.strip()
    _ensure_specialty_name_free(name)
    try:
        with transaction.atomic():
            specialty = Specialty.objects.create(name=name)
    except IntegrityError as exc:
        raise _specialty_exists() from exc
    audit("specialty.created", request=request, entity=specialty)
    return specialty


def update_specialty(*, specialty: Specialty, request=None, **data) -> Specialty:
    if "name" in data:
        data["name"] = data["name"].strip()
        _ensure_specialty_name_free(data["name"], exclude_id=specialty.id)
    for key in ("name", "is_active"):
        if key in data:
            setattr(specialty, key, data[key])
    specialty.save()
    audit("specialty.changed", request=request, entity=specialty)
    return specialty


# --- Mecânicos ----------------------------------------------------------------------


def _ensure_user_linkable(user) -> None:
    """Só utilizadores activos com perfil Mecânico, sem outra ficha de mecânico."""
    if user is None:
        return
    if Mechanic.objects.filter(user=user).exists():
        raise DomainError(
            "Este utilizador já tem um perfil de mecânico.", code="MECHANIC_USER_LINKED"
        )
    if not user.is_active or user.role not in TECHNICAL_ROLES:
        raise serializers.ValidationError(
            {"user": ["O utilizador tem de ser Mecânico ou Chefe de oficina e estar activo."]}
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


def _ensure_code_free(code: str, exclude_id=None) -> None:
    if not code:
        return
    queryset = Mechanic.objects.filter(employee_code=code)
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
                mechanic=mechanic,
                specialty=item["specialty"],
                level=item["level"],
            )
            for item in skills
        ]
    )


@transaction.atomic
def create_mechanic(*, specialties: list[dict] | None = None, request=None, **data) -> Mechanic:
    clean = _clean(data)
    _ensure_user_linkable(clean.get("user"))
    _ensure_code_free(clean.get("employee_code", ""))
    mechanic = _save(Mechanic(**clean))
    _set_skills(mechanic, specialties or [])
    audit("mechanic.created", request=request, entity=mechanic)
    return mechanic


@transaction.atomic
def update_mechanic(
    *,
    mechanic: Mechanic,
    specialties: list[dict] | None = None,
    request=None,
    **data,
) -> Mechanic:
    clean = _clean(data)
    if "user" in clean and clean["user"] != mechanic.user:
        _ensure_user_linkable(clean["user"])
    if "employee_code" in clean:
        _ensure_code_free(clean["employee_code"], exclude_id=mechanic.id)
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
        entity=mechanic,
    )
    return mechanic


# --- Horário semanal ----------------------------------------------------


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
        [WorkSchedule(mechanic=mechanic, **slot) for slot in ordered]
    )
    audit(
        "mechanic.schedule_changed",
        request=request,
        entity=mechanic,
        changes={"slots": len(created)},
    )
    return created


# --- Ausências ----------------------------------------------------------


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
        mechanic=mechanic,
        start_at=start_at,
        end_at=end_at,
        reason=reason.strip(),
        created_by=actor,
    )
    audit("mechanic.absence_added", request=request, entity=absence)
    return absence


def remove_absence(*, absence: Absence, request=None) -> None:
    audit("mechanic.absence_removed", request=request, entity=absence)
    absence.delete()
