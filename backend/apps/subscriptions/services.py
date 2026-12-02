"""Regras comerciais: adesão, limites do plano e ciclo de vida da empresa."""

import calendar
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import status

from apps.core.exceptions import DomainError
from apps.tenants import services as tenant_services
from apps.tenants.models import Tenant, TenantStatus

from .models import LimitKey, Plan, Subscription, SubscriptionStatus
from .usage import current_usage, usage_for


def _add_months(start: date, months: int) -> date:
    month_index = start.month - 1 + months
    year, month = start.year + month_index // 12, month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def get_subscription(tenant: Tenant) -> Subscription:
    subscription = Subscription.objects.select_related("plan").filter(tenant=tenant).first()
    if subscription is None:
        raise DomainError(
            "A empresa não tem assinatura activa.",
            code="NO_SUBSCRIPTION",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return subscription


# --- Limites do plano (RF-SUB-03) ----------------------------------------------


def ensure_within_limit(*, tenant: Tenant, key: LimitKey, adding: int = 1) -> None:
    """Recusa a criação se exceder o limite do plano da empresa."""
    plan = get_subscription(tenant).plan
    maximum = plan.limit(key)
    if maximum is None:
        return
    current = usage_for(tenant, key)
    if current + adding > maximum:
        label = LimitKey(key).label
        raise DomainError(
            f"O plano {plan.name} permite no máximo {maximum} {label}. "
            "Contacte o suporte SysMach para mudar de plano.",
            code="PLAN_LIMIT_REACHED",
            status_code=status.HTTP_403_FORBIDDEN,
            details={"limit": LimitKey(key).value, "maximum": maximum, "current": current},
        )


def _exceeded_limits(tenant: Tenant, plan: Plan) -> dict[str, dict[str, int]]:
    exceeded = {}
    for key, used in current_usage(tenant).items():
        maximum = plan.limit(key)
        if maximum is not None and used > maximum:
            exceeded[key] = {"maximum": maximum, "current": used}
    return exceeded


# --- Planos (Super Administrador) ------------------------------------------------

_PLAN_FIELDS = (
    "code",
    "name",
    "monthly_price",
    "trial_days",
    "max_workshops",
    "max_users",
    "max_orders_month",
    "max_storage_mb",
    "is_active",
)


def create_plan(**data) -> Plan:
    data = {key: value for key, value in data.items() if key in _PLAN_FIELDS}
    if Plan.objects.filter(code=data["code"]).exists():
        raise DomainError("Já existe um plano com este código.", code="PLAN_CODE_EXISTS")
    plan = Plan(**data)
    plan.full_clean()
    plan.save()
    return plan


def update_plan(*, plan: Plan, **data) -> Plan:
    for key, value in data.items():
        if key in _PLAN_FIELDS and key != "code":  # o código identifica o plano: imutável
            setattr(plan, key, value)
    plan.full_clean()
    plan.save()
    return plan


# --- Adesão e ciclo de vida (UC-01, UC-19) ----------------------------------------


@transaction.atomic
def onboard_tenant(
    *,
    plan: Plan,
    legal_name: str,
    trade_name: str,
    nif: str,
    email: str = "",
    phone: str = "",
) -> Subscription:
    """Regista uma empresa nova com a respectiva assinatura (período de teste)."""
    if not plan.is_active:
        raise DomainError("O plano escolhido não está disponível.", code="PLAN_INACTIVE")
    today = timezone.localdate()
    on_trial = plan.trial_days > 0
    tenant = tenant_services.create_tenant(
        legal_name=legal_name,
        trade_name=trade_name,
        nif=nif,
        email=email,
        phone=phone,
        status=TenantStatus.EM_TESTE if on_trial else TenantStatus.ACTIVA,
    )
    subscription = Subscription(tenant=tenant, plan=plan)
    if on_trial:
        subscription.status = SubscriptionStatus.TRIAL
        subscription.trial_ends_at = today + timedelta(days=plan.trial_days)
    else:
        subscription.status = SubscriptionStatus.ACTIVE
        subscription.current_period_start = today
        subscription.current_period_end = _add_months(today, 1)
    subscription.save()
    return subscription


def _set_states(subscription: Subscription, sub_status: str, tenant_status: str) -> None:
    subscription.status = sub_status
    subscription.save()
    tenant = subscription.tenant
    tenant.status = tenant_status
    tenant.save(update_fields=["status", "updated_at"])


@transaction.atomic
def activate_subscription(*, subscription: Subscription, months: int = 1) -> Subscription:
    """Regista o pagamento: assinatura activa por `months` meses (cobrança manual na v1)."""
    if subscription.status == SubscriptionStatus.CANCELLED:
        raise DomainError("A assinatura está cancelada.", code="SUBSCRIPTION_CANCELLED")
    if months < 1:
        raise DomainError("Número de meses inválido.", code="INVALID_PERIOD", status_code=400)
    today = timezone.localdate()
    start = today
    if subscription.current_period_end and subscription.current_period_end > today:
        start = subscription.current_period_end  # renovação antecipada: prolonga
    subscription.current_period_start = start
    subscription.current_period_end = _add_months(start, months)
    _set_states(subscription, SubscriptionStatus.ACTIVE, TenantStatus.ACTIVA)
    return subscription


@transaction.atomic
def suspend_tenant(*, subscription: Subscription) -> Subscription:
    """Bloqueia o acesso da empresa (dados preservados — RF-TEN-03)."""
    if subscription.status == SubscriptionStatus.CANCELLED:
        raise DomainError("A assinatura está cancelada.", code="SUBSCRIPTION_CANCELLED")
    _set_states(subscription, SubscriptionStatus.SUSPENDED, TenantStatus.SUSPENSA)
    return subscription


@transaction.atomic
def reactivate_tenant(*, subscription: Subscription) -> Subscription:
    if subscription.status != SubscriptionStatus.SUSPENDED:
        raise DomainError("Só é possível reactivar uma empresa suspensa.", code="NOT_SUSPENDED")
    today = timezone.localdate()
    if (
        subscription.trial_ends_at
        and subscription.trial_ends_at >= today
        and not (subscription.current_period_end)
    ):
        _set_states(subscription, SubscriptionStatus.TRIAL, TenantStatus.EM_TESTE)
    else:
        _set_states(subscription, SubscriptionStatus.ACTIVE, TenantStatus.ACTIVA)
    return subscription


@transaction.atomic
def cancel_subscription(*, subscription: Subscription) -> Subscription:
    subscription.cancelled_at = timezone.now()
    _set_states(subscription, SubscriptionStatus.CANCELLED, TenantStatus.CANCELADA)
    return subscription


@transaction.atomic
def change_plan(*, subscription: Subscription, plan: Plan) -> Subscription:
    """Muda de plano, recusando se a utilização actual exceder os novos limites."""
    if not plan.is_active:
        raise DomainError("O plano escolhido não está disponível.", code="PLAN_INACTIVE")
    exceeded = _exceeded_limits(subscription.tenant, plan)
    if exceeded:
        raise DomainError(
            "A utilização actual excede os limites do novo plano.",
            code="PLAN_LIMITS_EXCEEDED",
            details=exceeded,
        )
    subscription.plan = plan
    subscription.save(update_fields=["plan", "updated_at"])
    return subscription
