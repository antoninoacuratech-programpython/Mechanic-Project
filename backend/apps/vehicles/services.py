"""Regras de negócio de veículos."""

import re

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.customers.models import Customer
from apps.customers.services import ensure_customer_active
from apps.tenants.models import Tenant

from .models import MileageReading, MileageSource, Vehicle, VehicleOwnership

_FIELDS = ("plate", "make", "model", "year", "color", "vin", "fuel_type", "notes")


def normalize_plate(plate: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (plate or "").upper())


def _clean(data: dict) -> dict:
    clean = {key: value for key, value in data.items() if key in _FIELDS}
    if "plate" in clean:
        clean["plate"] = re.sub(r"\s+", " ", clean["plate"].strip().upper())
        if len(normalize_plate(clean["plate"])) < 4:
            raise serializers.ValidationError({"plate": ["Matrícula inválida."]})
    if "vin" in clean:
        clean["vin"] = re.sub(r"\s", "", clean["vin"].upper())
    if clean.get("year") is not None:
        this_year = timezone.localdate().year
        if not 1900 <= clean["year"] <= this_year + 1:
            raise serializers.ValidationError({"year": [f"Ano entre 1900 e {this_year + 1}."]})
    for key in ("make", "model", "color"):
        if key in clean:
            clean[key] = clean[key].strip()
    return clean


def _ensure_unique(tenant: Tenant, plate_normalized: str, vin: str, exclude_id=None) -> None:
    others = Vehicle.objects.filter(tenant=tenant)
    if exclude_id:
        others = others.exclude(id=exclude_id)
    existing = others.filter(plate_normalized=plate_normalized).select_related("customer").first()
    if existing:
        raise DomainError(
            f"A matrícula já está registada (cliente {existing.customer.name}).",
            code="VEHICLE_PLATE_EXISTS",
            details={"vehicle_id": str(existing.id), "customer_id": str(existing.customer_id)},
        )
    if vin and others.filter(vin=vin).exists():
        raise DomainError("O número de chassis já está registado.", code="VEHICLE_VIN_EXISTS")


def _save(vehicle: Vehicle) -> Vehicle:
    try:
        with transaction.atomic():
            vehicle.full_clean()
            vehicle.save()
    except IntegrityError as exc:
        raise DomainError(
            "Matrícula ou chassis já registado.", code="VEHICLE_PLATE_EXISTS"
        ) from exc
    return vehicle


@transaction.atomic
def create_vehicle(
    *,
    tenant: Tenant,
    customer: Customer,
    current_mileage: int = 0,
    actor=None,
    request=None,
    **data,
) -> Vehicle:
    ensure_customer_active(customer)
    clean = _clean(data)
    vehicle = Vehicle(tenant=tenant, customer=customer, **clean)
    vehicle.plate_normalized = normalize_plate(vehicle.plate)
    _ensure_unique(tenant, vehicle.plate_normalized, vehicle.vin)
    vehicle.current_mileage = current_mileage or 0
    _save(vehicle)
    VehicleOwnership.objects.create(
        tenant=tenant, vehicle=vehicle, customer=customer, start_date=timezone.localdate()
    )
    if vehicle.current_mileage:
        MileageReading.objects.create(
            tenant=tenant,
            vehicle=vehicle,
            value=vehicle.current_mileage,
            source=MileageSource.MANUAL,
            recorded_by=actor,
        )
    audit(
        "vehicle.created",
        request=request,
        tenant=tenant,
        entity=vehicle,
        changes={"plate": vehicle.plate, "customer": str(customer.id)},
    )
    return vehicle


def update_vehicle(*, vehicle: Vehicle, request=None, **data) -> Vehicle:
    clean = _clean(data)
    if "plate" in clean or "vin" in clean:
        _ensure_unique(
            vehicle.tenant,
            normalize_plate(clean.get("plate", vehicle.plate)),
            clean.get("vin", vehicle.vin),
            exclude_id=vehicle.id,
        )
    changed = sorted(k for k, v in clean.items() if getattr(vehicle, k) != v)
    for key, value in clean.items():
        setattr(vehicle, key, value)
    vehicle.plate_normalized = normalize_plate(vehicle.plate)
    _save(vehicle)
    if changed:
        audit(
            "vehicle.changed",
            request=request,
            tenant=vehicle.tenant,
            entity=vehicle,
            changes={"fields": changed},
        )
    return vehicle


@transaction.atomic
def transfer_ownership(*, vehicle: Vehicle, customer: Customer, request=None) -> Vehicle:
    """Muda o proprietário mantendo o histórico (RF-VEH-04)."""
    if customer.id == vehicle.customer_id:
        raise DomainError("O cliente indicado já é o proprietário.", code="SAME_OWNER")
    ensure_customer_active(customer)
    vehicle = Vehicle.objects.select_for_update(of=("self",)).get(pk=vehicle.pk)
    today = timezone.localdate()
    previous = vehicle.customer_id
    VehicleOwnership.objects.filter(vehicle=vehicle, end_date__isnull=True).update(end_date=today)
    VehicleOwnership.objects.create(
        tenant=vehicle.tenant, vehicle=vehicle, customer=customer, start_date=today
    )
    vehicle.customer = customer
    vehicle.save(update_fields=["customer", "updated_at"])
    audit(
        "vehicle.ownership_transferred",
        request=request,
        tenant=vehicle.tenant,
        entity=vehicle,
        changes={"from": str(previous), "to": str(customer.id)},
    )
    return vehicle


@transaction.atomic
def record_mileage(
    *,
    vehicle: Vehicle,
    value: int,
    source: str = MileageSource.MANUAL,
    source_id=None,
    override_reason: str = "",
    actor=None,
    request=None,
) -> MileageReading:
    """Regista uma leitura. Valor inferior ao actual exige justificação (RF-VEH-07),
    ex.: substituição do painel de instrumentos."""
    vehicle = Vehicle.objects.select_for_update(of=("self",)).get(pk=vehicle.pk)
    override_reason = (override_reason or "").strip()
    if value < vehicle.current_mileage and not override_reason:
        raise DomainError(
            f"A quilometragem indicada é inferior à actual ({vehicle.current_mileage} km). "
            "Indique a justificação.",
            code="MILEAGE_DECREASE_REQUIRES_REASON",
            details={"current": vehicle.current_mileage, "value": value},
        )
    reading = MileageReading.objects.create(
        tenant=vehicle.tenant,
        vehicle=vehicle,
        value=value,
        source=source,
        source_id=source_id,
        override_reason=override_reason,
        recorded_by=actor,
    )
    vehicle.current_mileage = value
    vehicle.save(update_fields=["current_mileage", "updated_at"])
    if override_reason:
        audit(
            "vehicle.mileage_decreased",
            request=request,
            tenant=vehicle.tenant,
            entity=vehicle,
            changes={"value": value, "reason": override_reason},
        )
    return reading


def set_vehicle_active(*, vehicle: Vehicle, active: bool, request=None) -> Vehicle:
    if active:
        ensure_customer_active(vehicle.customer)
    vehicle.is_active = active
    vehicle.save(update_fields=["is_active", "updated_at"])
    audit(
        "vehicle.activated" if active else "vehicle.deactivated",
        request=request,
        tenant=vehicle.tenant,
        entity=vehicle,
    )
    return vehicle
