"""Regras de negócio de clientes."""

from django.db import IntegrityError, transaction
from rest_framework import serializers, status

from apps.core.audit import audit
from apps.core.exceptions import DomainError
from apps.core.phone import InvalidPhone, normalize_phone
from apps.tenants.models import Tenant
from apps.tenants.services import normalize_nif

from .models import Customer, CustomerContact

_FIELDS = (
    "customer_type",
    "name",
    "nif",
    "id_document_number",
    "phone",
    "email",
    "address",
    "notes",
    "marketing_consent",
)


def _clean(data: dict) -> dict:
    clean = {key: value for key, value in data.items() if key in _FIELDS}
    if "name" in clean:
        clean["name"] = clean["name"].strip()
    if "nif" in clean:
        clean["nif"] = normalize_nif(clean["nif"])
    if "email" in clean:
        clean["email"] = clean["email"].strip().lower()
    if "phone" in clean:
        try:
            clean["phone"] = normalize_phone(clean["phone"])
        except InvalidPhone as exc:
            raise serializers.ValidationError({"phone": [str(exc)]}) from exc
    return clean


def _ensure_nif_available(tenant: Tenant, nif: str, exclude_id=None) -> None:
    if not nif:
        return
    queryset = Customer.objects.filter(tenant=tenant, nif=nif)
    if exclude_id:
        queryset = queryset.exclude(id=exclude_id)
    existing = queryset.first()
    if existing:
        raise DomainError(
            "Já existe um cliente com este NIF.",
            code="CUSTOMER_NIF_EXISTS",
            details={"customer_id": str(existing.id), "customer_name": existing.name},
        )


def _warn_duplicate_phone(tenant: Tenant, phone: str, exclude_id=None) -> None:
    """RF-CUS-06: o mesmo telefone pode pertencer a outra pessoa da família, por isso
    não é proibido — mas obriga a confirmar (`confirm_duplicate`)."""
    if not phone:
        return
    queryset = Customer.objects.filter(tenant=tenant, phone=phone)
    if exclude_id:
        queryset = queryset.exclude(id=exclude_id)
    existing = queryset.first()
    if existing:
        raise DomainError(
            f"O telefone já está registado para {existing.name}. Confirme se é outro cliente.",
            code="POSSIBLE_DUPLICATE_CUSTOMER",
            details={"customer_id": str(existing.id), "customer_name": existing.name},
        )


def _save(customer: Customer) -> Customer:
    try:
        with transaction.atomic():
            customer.full_clean()
            customer.save()
    except IntegrityError as exc:  # corrida no NIF
        raise DomainError("Já existe um cliente com este NIF.", code="CUSTOMER_NIF_EXISTS") from exc
    return customer


def create_customer(
    *, tenant: Tenant, actor=None, confirm_duplicate: bool = False, request=None, **data
) -> Customer:
    clean = _clean(data)
    _ensure_nif_available(tenant, clean.get("nif", ""))
    if not confirm_duplicate:
        _warn_duplicate_phone(tenant, clean.get("phone", ""))
    customer = _save(Customer(tenant=tenant, created_by=actor, **clean))
    audit("customer.created", request=request, tenant=tenant, entity=customer)
    return customer


def update_customer(
    *, customer: Customer, confirm_duplicate: bool = False, request=None, **data
) -> Customer:
    clean = _clean(data)
    if "nif" in clean:
        _ensure_nif_available(customer.tenant, clean["nif"], exclude_id=customer.id)
    if "phone" in clean and clean["phone"] != customer.phone and not confirm_duplicate:
        _warn_duplicate_phone(customer.tenant, clean["phone"], exclude_id=customer.id)
    changed = sorted(k for k, v in clean.items() if getattr(customer, k) != v)
    for key, value in clean.items():
        setattr(customer, key, value)
    _save(customer)
    if changed:
        audit(
            "customer.changed",
            request=request,
            tenant=customer.tenant,
            entity=customer,
            changes={"fields": changed},
        )
    return customer


def set_customer_active(*, customer: Customer, active: bool, request=None) -> Customer:
    """Clientes não se eliminam (têm histórico): desactivam-se (RF-CUS-02)."""
    customer.is_active = active
    customer.save(update_fields=["is_active", "updated_at"])
    audit(
        "customer.activated" if active else "customer.deactivated",
        request=request,
        tenant=customer.tenant,
        entity=customer,
    )
    return customer


# --- Contactos ------------------------------------------------------------------

_CONTACT_FIELDS = ("name", "role", "phone", "email")


def _clean_contact(data: dict) -> dict:
    clean = {key: value for key, value in data.items() if key in _CONTACT_FIELDS}
    if "phone" in clean:
        try:
            clean["phone"] = normalize_phone(clean["phone"])
        except InvalidPhone as exc:
            raise serializers.ValidationError({"phone": [str(exc)]}) from exc
    if "email" in clean:
        clean["email"] = clean["email"].strip().lower()
    return clean


def add_contact(*, customer: Customer, request=None, **data) -> CustomerContact:
    contact = CustomerContact(tenant=customer.tenant, customer=customer, **_clean_contact(data))
    contact.full_clean()
    contact.save()
    audit("customer.contact_added", request=request, tenant=customer.tenant, entity=contact)
    return contact


def update_contact(*, contact: CustomerContact, request=None, **data) -> CustomerContact:
    for key, value in _clean_contact(data).items():
        setattr(contact, key, value)
    contact.full_clean()
    contact.save()
    return contact


def remove_contact(*, contact: CustomerContact, request=None) -> None:
    audit(
        "customer.contact_removed",
        request=request,
        tenant=contact.tenant,
        entity=contact,
        changes={"name": contact.name},
    )
    contact.delete()


def ensure_customer_active(customer: Customer) -> None:
    """Usado pelos módulos que associam registos a clientes (veículos, agendamentos, OS)."""
    if not customer.is_active:
        raise DomainError(
            "O cliente está desactivado.",
            code="CUSTOMER_INACTIVE",
            status_code=status.HTTP_409_CONFLICT,
        )
