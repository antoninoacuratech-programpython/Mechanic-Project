"""Consultas reutilizáveis sobre utilizadores e vínculos."""

from django.db.models import QuerySet

from apps.tenants.models import OPERATIONAL_STATUSES, Tenant

from .models import Membership, Role, User


def memberships_for_user(user: User) -> QuerySet[Membership]:
    """Vínculos activos do utilizador (incluindo empresas suspensas)."""
    return (
        Membership.objects.filter(user=user, is_active=True)
        .select_related("tenant")
        .order_by("tenant__trade_name")
    )


def count_staff_users(tenant: Tenant) -> int:
    """Utilizadores activos da equipa (perfil ≠ CUSTOMER) — limite do plano."""
    return (
        Membership.objects.filter(tenant=tenant, is_active=True).exclude(role=Role.CUSTOMER).count()
    )


def usable_memberships(user: User) -> QuerySet[Membership]:
    """Vínculos activos cuja empresa pode usar o sistema (RF-TEN-03)."""
    return memberships_for_user(user).filter(tenant__status__in=OPERATIONAL_STATUSES)
