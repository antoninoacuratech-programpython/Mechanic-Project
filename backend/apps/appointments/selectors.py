"""Consultas de agendamentos com âmbito de oficina e de perfil (matriz 02 §3)."""

from datetime import datetime

from django.db.models import QuerySet

from apps.accounts.models import Membership, Role
from apps.mechanics.models import Mechanic
from apps.tenants.models import Tenant
from apps.workshops.selectors import accessible_workshop_ids

from .models import BLOCKING_STATUSES, Appointment


def appointments_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[Appointment]:
    """Oficinas acessíveis; o Mecânico vê apenas os agendamentos a si atribuídos (L(p))."""
    queryset = Appointment.objects.filter(
        tenant=tenant,
        workshop_id__in=accessible_workshop_ids(tenant=tenant, membership=membership),
    )
    if membership.role == Role.MECHANIC:
        queryset = queryset.filter(assigned_mechanic__user_id=membership.user_id)
    return queryset.select_related(
        "workshop", "customer", "vehicle", "assigned_mechanic", "created_by", "diagnostic"
    )


def overlapping_appointments(
    mechanic: Mechanic, start: datetime, end: datetime, exclude_id=None
) -> QuerySet[Appointment]:
    """Agendamentos activos do mesmo responsável que se sobrepõem a [start, end)."""
    queryset = Appointment.objects.filter(
        assigned_mechanic=mechanic,
        status__in=BLOCKING_STATUSES,
        start_at__lt=end,
        end_at__gt=start,
    )
    if exclude_id:
        queryset = queryset.exclude(id=exclude_id)
    return queryset.select_related("vehicle")
