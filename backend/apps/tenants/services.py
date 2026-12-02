"""Operações de escrita sobre empresas (regras de negócio)."""

import re

from django.db import transaction
from django.utils.text import slugify

from apps.core.audit import audit
from apps.core.exceptions import DomainError

from .models import Tenant, TenantSettings, TenantStatus


def normalize_nif(nif: str) -> str:
    """NIF em maiúsculas, sem espaços nem separadores."""
    return re.sub(r"[\s.\-/]", "", nif or "").upper()


def _unique_slug(base: str) -> str:
    root = slugify(base)[:50] or "empresa"
    slug, suffix = root, 2
    while Tenant.objects.filter(slug=slug).exists():
        slug = f"{root}-{suffix}"
        suffix += 1
    return slug


@transaction.atomic
def create_tenant(
    *,
    legal_name: str,
    trade_name: str,
    nif: str,
    email: str = "",
    phone: str = "",
    status: str = TenantStatus.EM_TESTE,
) -> Tenant:
    """Cria a empresa e as respectivas configurações (UC-01)."""
    normalized_nif = normalize_nif(nif)
    if not normalized_nif:
        raise DomainError("O NIF é obrigatório.", code="NIF_REQUIRED", status_code=400)
    if Tenant.objects.filter(nif=normalized_nif).exists():
        raise DomainError("Já existe uma empresa registada com este NIF.", code="TENANT_NIF_EXISTS")

    tenant = Tenant(
        legal_name=legal_name.strip(),
        trade_name=trade_name.strip(),
        nif=normalized_nif,
        slug=_unique_slug(trade_name),
        email=email.strip().lower(),
        phone=phone.strip(),
        status=status,
    )
    tenant.full_clean()
    tenant.save()
    TenantSettings.objects.create(tenant=tenant)
    return tenant


_PROFILE_FIELDS = ("legal_name", "trade_name", "email", "phone")
_SETTINGS_FIELDS = ("timezone", "default_vat_rate", "allow_negative_stock", "quote_validity_days")


@transaction.atomic
def update_company(*, tenant: Tenant, profile: dict, settings: dict, request=None) -> Tenant:
    """Edição pela própria empresa (RF-TEN-04).

    NIF, estado e plano não são editáveis aqui: o NIF identifica a empresa na
    plataforma e o estado/plano são geridos pela administração SysMach.
    """
    for key, value in profile.items():
        if key in _PROFILE_FIELDS:
            setattr(tenant, key, value.strip().lower() if key == "email" else value.strip())
    tenant.full_clean()
    tenant.save()

    tenant_settings = tenant.settings
    for key, value in settings.items():
        if key in _SETTINGS_FIELDS:
            setattr(tenant_settings, key, value)
    tenant_settings.full_clean()
    tenant_settings.save()
    audit(
        "tenant.changed",
        request=request,
        tenant=tenant,
        entity=tenant,
        changes={"profile": sorted(profile), "settings": sorted(settings)},
    )
    return tenant
