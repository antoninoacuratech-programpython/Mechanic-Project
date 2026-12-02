"""Planos, limites, ciclo de vida e consola da plataforma (Tarefa 2.4)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services as account_services
from apps.accounts.models import Role, User
from apps.accounts.tests.factories import UserFactory
from apps.core.exceptions import DomainError
from apps.subscriptions import services
from apps.subscriptions.models import Plan, SubscriptionStatus
from apps.tenants.models import TenantStatus
from apps.tenants.tests.factories import TenantFactory
from apps.workshops.tests.factories import WorkshopFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def small_plan():
    return Plan.objects.create(
        code="basico",
        name="Básico",
        monthly_price=15000,
        trial_days=14,
        max_workshops=1,
        max_users=2,
    )


@pytest.fixture
def big_plan():
    return Plan.objects.create(code="pro", name="Pro", monthly_price=45000, trial_days=0)


@pytest.fixture
def admin_client(client_for):
    admin = User.objects.create_superuser(email="root@mecanicapro.ao", password="x" * 12)
    return client_for(admin)


# --- Adesão e ciclo de vida -------------------------------------------------------


def test_onboarding_with_trial(small_plan):
    subscription = services.onboard_tenant(
        plan=small_plan, legal_name="Auto Sul, Lda", trade_name="Auto Sul", nif="5000111222"
    )

    assert subscription.status == SubscriptionStatus.TRIAL
    assert subscription.trial_ends_at == timezone.localdate() + timedelta(days=14)
    assert subscription.tenant.status == TenantStatus.EM_TESTE
    assert subscription.tenant.settings.currency == "AOA"


def test_onboarding_without_trial_is_active(big_plan):
    subscription = services.onboard_tenant(
        plan=big_plan, legal_name="A", trade_name="A", nif="5000111223"
    )

    assert subscription.status == SubscriptionStatus.ACTIVE
    assert subscription.tenant.status == TenantStatus.ACTIVA
    assert subscription.current_period_end > subscription.current_period_start


def test_inactive_plan_cannot_be_subscribed(small_plan):
    small_plan.is_active = False
    small_plan.save()

    with pytest.raises(DomainError) as exc:
        services.onboard_tenant(plan=small_plan, legal_name="A", trade_name="A", nif="1")

    assert exc.value.get_codes() == "PLAN_INACTIVE"


def test_suspend_reactivate_cancel_keep_tenant_status_in_sync(small_plan):
    subscription = TenantFactory(plan=small_plan).subscription

    services.suspend_tenant(subscription=subscription)
    assert subscription.tenant.status == TenantStatus.SUSPENSA
    services.reactivate_tenant(subscription=subscription)
    assert subscription.status == SubscriptionStatus.TRIAL  # ainda no período de teste
    assert subscription.tenant.status == TenantStatus.EM_TESTE
    services.cancel_subscription(subscription=subscription)
    assert subscription.tenant.status == TenantStatus.CANCELADA
    assert subscription.cancelled_at is not None


def test_activation_extends_period(small_plan):
    subscription = TenantFactory(plan=small_plan).subscription

    services.activate_subscription(subscription=subscription, months=1)
    first_end = subscription.current_period_end
    services.activate_subscription(subscription=subscription, months=2)

    assert subscription.status == SubscriptionStatus.ACTIVE
    assert subscription.tenant.status == TenantStatus.ACTIVA
    assert subscription.current_period_end > first_end


def test_cancelled_subscription_cannot_be_activated(small_plan):
    subscription = TenantFactory(plan=small_plan).subscription
    services.cancel_subscription(subscription=subscription)

    with pytest.raises(DomainError) as exc:
        services.activate_subscription(subscription=subscription)

    assert exc.value.get_codes() == "SUBSCRIPTION_CANCELLED"


# --- Limites do plano (RF-SUB-03) ---------------------------------------------------


def test_workshop_limit_blocks_creation(small_plan):
    tenant = TenantFactory(plan=small_plan)
    from apps.workshops import services as workshop_services

    workshop_services.create_workshop(tenant=tenant, name="Sede", code="SEDE")
    with pytest.raises(DomainError) as exc:
        workshop_services.create_workshop(tenant=tenant, name="Filial", code="FIL")

    assert exc.value.get_codes() == "PLAN_LIMIT_REACHED"
    assert exc.value.details == {"limit": "max_workshops", "maximum": 1, "current": 1}


def test_deactivated_workshops_do_not_count_but_reactivation_does(small_plan):
    from apps.workshops import services as workshop_services

    tenant = TenantFactory(plan=small_plan)
    branch = WorkshopFactory(tenant=tenant, is_active=False)
    workshop_services.create_workshop(tenant=tenant, name="Sede", code="SEDE")

    with pytest.raises(DomainError) as exc:
        workshop_services.set_workshop_active(workshop=branch, active=True)

    assert exc.value.get_codes() == "PLAN_LIMIT_REACHED"


def test_user_limit_counts_staff_but_not_customers(small_plan):
    tenant = TenantFactory(plan=small_plan)
    for _ in range(2):
        account_services.add_membership(tenant=tenant, user=UserFactory(), role=Role.MECHANIC)

    # Clientes do portal não contam para o limite.
    account_services.add_membership(tenant=tenant, user=UserFactory(), role=Role.CUSTOMER)
    with pytest.raises(DomainError) as exc:
        account_services.add_membership(tenant=tenant, user=UserFactory(), role=Role.FINANCE)

    assert exc.value.get_codes() == "PLAN_LIMIT_REACHED"


def test_downgrade_refused_when_usage_exceeds_new_limits(big_plan, small_plan):
    tenant = TenantFactory(plan=big_plan)
    WorkshopFactory(tenant=tenant)
    WorkshopFactory(tenant=tenant)

    with pytest.raises(DomainError) as exc:
        services.change_plan(subscription=tenant.subscription, plan=small_plan)

    assert exc.value.get_codes() == "PLAN_LIMITS_EXCEEDED"
    assert exc.value.details["max_workshops"] == {"maximum": 1, "current": 2}


def test_upgrade_is_allowed(big_plan, small_plan):
    subscription = TenantFactory(plan=small_plan).subscription

    services.change_plan(subscription=subscription, plan=big_plan)

    assert subscription.plan == big_plan


# --- Consola da plataforma (API) ------------------------------------------------------

PLANS = reverse("platform:plan-list")
TENANTS = reverse("platform:tenant-list")


def tenant_action(tenant, name):
    return reverse(f"platform:tenant-{name}", kwargs={"pk": tenant.pk})


def test_platform_admin_onboards_tenant_via_api(admin_client, small_plan):
    response = admin_client.post(
        TENANTS,
        {
            "legal_name": "Auto Norte, Lda",
            "trade_name": "Auto Norte",
            "nif": "5000999",
            "plan": "basico",
        },
        format="json",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "EM_TESTE"
    assert body["subscription"]["plan"]["code"] == "basico"
    assert body["subscription"]["status"] == "TRIAL"


def test_platform_admin_suspends_and_user_is_blocked(admin_client, client_for):
    tenant = TenantFactory()
    owner = UserFactory()
    membership = account_services.add_membership(tenant=tenant, user=owner, role=Role.OWNER)
    owner_client = client_for(owner, membership)

    response = admin_client.post(tenant_action(tenant, "suspend"))
    blocked = owner_client.get(reverse("accounts:auth-me"))

    assert response.status_code == 200
    assert response.json()["status"] == "SUSPENSA"
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "TENANT_SUSPENDED"


def test_platform_usage_endpoint(admin_client, small_plan):
    tenant = TenantFactory(plan=small_plan)
    WorkshopFactory(tenant=tenant)

    body = admin_client.get(tenant_action(tenant, "usage")).json()

    assert body["usage"]["max_workshops"] == 1
    assert body["plan"]["max_workshops"] == 1


def test_plan_code_is_immutable(admin_client, small_plan):
    url = reverse("platform:plan-detail", kwargs={"pk": small_plan.pk})

    response = admin_client.patch(
        url, {"code": "outro", "monthly_price": "20000.00"}, format="json"
    )

    small_plan.refresh_from_db()
    assert response.status_code == 200
    assert small_plan.code == "basico"
    assert str(small_plan.monthly_price) == "20000.00"


@pytest.mark.parametrize("role", [Role.OWNER, Role.ADMIN, Role.MECHANIC])
def test_company_users_cannot_use_platform_console(client_for, role):
    tenant = TenantFactory()
    user = UserFactory()
    membership = account_services.add_membership(tenant=tenant, user=user, role=role)
    client = client_for(user, membership)

    assert client.get(TENANTS).status_code == 403
    assert client.get(PLANS).status_code == 403
    assert client.post(tenant_action(tenant, "suspend")).status_code == 403
    tenant.refresh_from_db()
    assert tenant.status == TenantStatus.EM_TESTE


def test_platform_requires_authentication(api_client):
    assert api_client.get(TENANTS).status_code == 401
