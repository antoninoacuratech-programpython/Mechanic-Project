"""Consultas sobre oficinas, sempre com empresa e âmbito do utilizador."""

from django.db.models import QuerySet

from apps.accounts.models import Membership
from apps.tenants.models import Tenant

from .models import Workshop


def workshops_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[Workshop]:
    """Oficinas visíveis para a membership (RF-WSH-04).

    Perfis com `all_workshops` vêem todas as oficinas da empresa; os restantes
    apenas as atribuídas em WorkshopAccess.
    """
    queryset = Workshop.objects.filter(tenant=tenant)
    if not membership.all_workshops:
        queryset = queryset.filter(accesses__membership=membership)
    return queryset


def count_active_workshops(tenant: Tenant) -> int:
    """Oficinas activas — limite do plano (oficinas desactivadas não contam)."""
    return Workshop.objects.filter(tenant=tenant, is_active=True).count()


def accessible_workshop_ids(*, tenant: Tenant, membership: Membership) -> set:
    """IDs das oficinas acessíveis — para filtrar dados operacionais (Fase 3+)."""
    return set(
        workshops_for_membership(tenant=tenant, membership=membership).values_list("id", flat=True)
    )
