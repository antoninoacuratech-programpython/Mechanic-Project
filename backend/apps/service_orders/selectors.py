"""Consultas de orçamentos, OS e tarefas com âmbito de oficina e de perfil (02 §3)."""

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.accounts.models import Membership, Role
from apps.tenants.models import Tenant
from apps.workshops.selectors import accessible_workshop_ids

from .models import Quote, ServiceOrder, ServiceOrderTask


def count_orders_this_month(tenant: Tenant) -> int:
    """OS abertas no mês corrente (hora local) — limite `max_orders_month` do plano."""
    today = timezone.localdate()
    start = timezone.make_aware(timezone.datetime(today.year, today.month, 1))
    return ServiceOrder.objects.filter(tenant=tenant, created_at__gte=start).count()


def _workshops(tenant: Tenant, membership: Membership):
    return accessible_workshop_ids(tenant=tenant, membership=membership)


def orders_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[ServiceOrder]:
    """Oficinas acessíveis; o Mecânico vê as OS onde tem tarefas ou é responsável (L(p))."""
    queryset = ServiceOrder.objects.filter(
        tenant=tenant, workshop_id__in=_workshops(tenant, membership)
    )
    if membership.role == Role.MECHANIC:
        mine = ServiceOrder.objects.filter(
            Q(tasks__mechanic__user_id=membership.user_id)
            | Q(responsible__user_id=membership.user_id),
            tenant=tenant,
        ).values("id")
        queryset = queryset.filter(id__in=mine)
    return queryset.select_related("workshop", "customer", "vehicle", "responsible", "diagnostic")


def quotes_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[Quote]:
    """Oficinas acessíveis; o Mecânico só vê orçamentos das suas OS ou dos seus diagnósticos."""
    queryset = Quote.objects.filter(tenant=tenant, workshop_id__in=_workshops(tenant, membership))
    if membership.role == Role.MECHANIC:
        orders = orders_for_membership(tenant=tenant, membership=membership).values("id")
        queryset = queryset.filter(
            Q(service_order_id__in=orders) | Q(diagnostic__performed_by__user_id=membership.user_id)
        )
    return queryset.select_related("workshop", "customer", "vehicle", "service_order", "diagnostic")


def tasks_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[ServiceOrderTask]:
    """Tarefas das OS visíveis; o Mecânico só as suas."""
    queryset = ServiceOrderTask.objects.filter(
        tenant=tenant, service_order__workshop_id__in=_workshops(tenant, membership)
    )
    if membership.role == Role.MECHANIC:
        queryset = queryset.filter(mechanic__user_id=membership.user_id)
    return queryset.select_related("service_order", "service_order__vehicle", "mechanic")
