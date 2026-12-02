"""Endpoints da própria empresa: /tenant/ e /tenant/subscription/ (Tarefa 2.4)."""

import pytest
from django.urls import reverse

from apps.accounts import services as account_services
from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.tenants.tests.factories import TenantFactory

pytestmark = pytest.mark.django_db

COMPANY = reverse("workshops:company")
SUBSCRIPTION = reverse("workshops:company-subscription")


@pytest.fixture
def company():
    return TenantFactory(trade_name="Auto Luanda", nif="5417000001")


@pytest.fixture
def as_role(company, client_for):
    def make(role):
        membership = account_services.add_membership(tenant=company, user=UserFactory(), role=role)
        return client_for(membership.user, membership)

    return make


def test_staff_reads_own_company(as_role):
    body = as_role(Role.MECHANIC).get(COMPANY).json()

    assert body["trade_name"] == "Auto Luanda"
    assert body["settings"]["currency"] == "AOA"
    assert body["settings"]["default_vat_rate"] is None


def test_owner_updates_profile_and_settings(as_role, company):
    response = as_role(Role.OWNER).patch(
        COMPANY,
        {
            "phone": "+244923000000",
            "settings": {"default_vat_rate": "14.00", "quote_validity_days": 30},
        },
        format="json",
    )

    assert response.status_code == 200
    company.refresh_from_db()
    company.settings.refresh_from_db()
    assert company.phone == "+244923000000"
    assert str(company.settings.default_vat_rate) == "14.00"
    assert company.settings.quote_validity_days == 30


def test_nif_status_and_currency_are_not_editable(as_role, company):
    as_role(Role.OWNER).patch(
        COMPANY,
        {"nif": "999", "status": "ACTIVA", "settings": {"currency": "USD"}},
        format="json",
    )

    company.refresh_from_db()
    company.settings.refresh_from_db()
    assert company.nif == "5417000001"
    assert company.status == "EM_TESTE"
    assert company.settings.currency == "AOA"


def test_invalid_vat_rate_is_rejected(as_role):
    response = as_role(Role.OWNER).patch(
        COMPANY, {"settings": {"default_vat_rate": "150.00"}}, format="json"
    )

    assert response.status_code == 400


@pytest.mark.parametrize("role", [Role.MANAGER, Role.RECEPTIONIST, Role.FINANCE])
def test_non_admin_cannot_edit_company(as_role, company, role):
    response = as_role(role).patch(COMPANY, {"trade_name": "Hackeado"}, format="json")

    company.refresh_from_db()
    assert response.status_code == 403
    assert company.trade_name == "Auto Luanda"


def test_owner_sees_subscription_with_usage(as_role):
    body = as_role(Role.OWNER).get(SUBSCRIPTION).json()

    assert body["status"] == "TRIAL"
    assert body["usage"]["max_users"] == 1  # o próprio Proprietário


def test_mechanic_cannot_see_subscription(as_role):
    assert as_role(Role.MECHANIC).get(SUBSCRIPTION).status_code == 403


def test_company_endpoints_always_use_session_company(as_role, company):
    """Não há identificador na URL: é impossível pedir a empresa de outro."""
    other = TenantFactory(trade_name="Concorrente")
    client = as_role(Role.OWNER)

    client.patch(COMPANY, {"id": str(other.pk), "trade_name": "Novo Nome"}, format="json")

    other.refresh_from_db()
    company.refresh_from_db()
    assert other.trade_name == "Concorrente"
    assert company.trade_name == "Novo Nome"
