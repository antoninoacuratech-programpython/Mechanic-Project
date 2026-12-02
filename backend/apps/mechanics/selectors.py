"""Consultas de mecânicos, sempre limitadas às oficinas acessíveis (RF-WSH-04)."""

from datetime import datetime

from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import Membership, Role
from apps.tenants.models import Tenant
from apps.workshops.selectors import accessible_workshop_ids

from .models import Absence, Mechanic

# Perfis que podem ter perfil de mecânico ligado ao utilizador.
LINKABLE_ROLES = (Role.MECHANIC, Role.WORKSHOP_CHIEF)


def mechanics_for_membership(*, tenant: Tenant, membership: Membership) -> QuerySet[Mechanic]:
    return Mechanic.objects.filter(
        tenant=tenant,
        workshop_id__in=accessible_workshop_ids(tenant=tenant, membership=membership),
    ).select_related("workshop", "user")


def linkable_memberships(tenant: Tenant) -> QuerySet[Membership]:
    """Membros activos (mecânicos e chefes de oficina) ainda sem perfil de mecânico."""
    linked = Mechanic.objects.filter(tenant=tenant, user__isnull=False).values("user_id")
    return (
        Membership.objects.filter(tenant=tenant, is_active=True, role__in=LINKABLE_ROLES)
        .exclude(user_id__in=linked)
        .select_related("user")
        .order_by("user__first_name", "user__last_name")
    )


def overlapping_absences(mechanic: Mechanic, start: datetime, end: datetime, exclude_id=None):
    queryset = Absence.objects.filter(mechanic=mechanic, start_at__lt=end, end_at__gt=start)
    if exclude_id:
        queryset = queryset.exclude(id=exclude_id)
    return queryset


INACTIVE = "MECHANIC_INACTIVE"
ABSENCE = "ABSENCE"
OUTSIDE_SCHEDULE = "OUTSIDE_SCHEDULE"


def availability_issues(mechanic: Mechanic, start: datetime, end: datetime) -> list[str]:
    """Motivos de indisponibilidade no intervalo [start, end) (lista vazia = disponível).

    - mecânico inactivo;
    - ausência que se sobreponha;
    - com horário semanal definido, o intervalo tem de caber num período desse dia
      (hora local da empresa); sem horário definido não há restrição de horas.
    """
    issues = []
    if not mechanic.is_active:
        issues.append(INACTIVE)
    if overlapping_absences(mechanic, start, end).exists():
        issues.append(ABSENCE)
    slots = list(mechanic.schedule.all())
    if slots:
        local_start, local_end = timezone.localtime(start), timezone.localtime(end)
        fits = local_start.date() == local_end.date() and any(
            slot.weekday == local_start.weekday()
            and slot.start_time <= local_start.time()
            and local_end.time() <= slot.end_time
            for slot in slots
        )
        if not fits:
            issues.append(OUTSIDE_SCHEDULE)
    return issues


def is_available(mechanic: Mechanic, start: datetime, end: datetime) -> bool:
    """Disponível no intervalo [start, end) — ver `availability_issues`."""
    return not availability_issues(mechanic, start, end)
