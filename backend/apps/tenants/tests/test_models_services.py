from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.core.exceptions import DomainError
from apps.tenants import services
from apps.tenants.models import TenantSettings, TenantStatus

from .factories import TenantFactory

pytestmark = pytest.mark.django_db


def test_create_tenant_creates_default_settings():
    tenant = services.create_tenant(
        legal_name="  Auto Luanda, Lda ", trade_name="Auto Luanda", nif="5417 123-456"
    )

    assert tenant.legal_name == "Auto Luanda, Lda"
    assert tenant.nif == "5417123456"
    assert tenant.slug == "auto-luanda"
    assert tenant.status == TenantStatus.EM_TESTE
    assert tenant.is_operational
    settings = tenant.settings
    assert settings.currency == "AOA"
    assert settings.timezone == "Africa/Luanda"
    # ADR-0008: IVA não é fixado no código.
    assert settings.default_vat_rate is None
    assert settings.allow_negative_stock is False


def test_duplicate_nif_is_rejected_even_with_different_formatting():
    services.create_tenant(legal_name="A", trade_name="A", nif="5417123456")

    with pytest.raises(DomainError) as exc:
        services.create_tenant(legal_name="B", trade_name="B", nif="5417 123 456")

    assert exc.value.get_codes() == "TENANT_NIF_EXISTS"


def test_empty_nif_is_rejected():
    with pytest.raises(DomainError) as exc:
        services.create_tenant(legal_name="A", trade_name="A", nif="  ")

    assert exc.value.get_codes() == "NIF_REQUIRED"


def test_slug_is_unique():
    first = TenantFactory(trade_name="Oficina Central")
    second = TenantFactory(trade_name="Oficina Central")

    assert first.slug == "oficina-central"
    assert second.slug == "oficina-central-2"


@pytest.mark.parametrize(
    ("status", "operational"),
    [
        (TenantStatus.EM_TESTE, True),
        (TenantStatus.ACTIVA, True),
        (TenantStatus.SUSPENSA, False),
        (TenantStatus.CANCELADA, False),
    ],
)
def test_operational_statuses(status, operational):
    tenant = TenantFactory(status=status)

    assert tenant.is_operational is operational


def test_invalid_timezone_fails_validation():
    settings = TenantFactory().settings
    settings.timezone = "Marte/Olympus"

    with pytest.raises(ValidationError):
        settings.full_clean()


def test_vat_rate_out_of_range_is_blocked_by_database():
    settings = TenantFactory().settings
    settings.default_vat_rate = Decimal("150.00")

    with pytest.raises(IntegrityError):
        settings.save()


def test_settings_are_one_per_tenant():
    tenant = TenantFactory()

    with pytest.raises(IntegrityError):
        TenantSettings.objects.create(tenant=tenant)
