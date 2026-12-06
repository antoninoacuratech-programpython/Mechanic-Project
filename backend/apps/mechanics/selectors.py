"""Consultas de mecânicos."""

from datetime import datetime

from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import TECHNICAL_ROLES, User

from .models import Absence, Mechanic


def mechanics_queryset() -> QuerySet[Mechanic]:
    return Mechanic.objects.select_related("user")


def mechanic_for_user(user) -> Mechanic | None:
    """Ficha de mecânico activa ligada ao utilizador (ou None)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    return Mechanic.objects.filter(user_id=user.pk, is_active=True).first()


def linkable_users() -> QuerySet[User]:
    """Utilizadores técnicos activos ainda sem ficha de mecânico."""
    linked = Mechanic.objects.filter(user__isnull=False).values("user_id")
    return (
        User.objects.filter(is_active=True, role__in=TECHNICAL_ROLES)
        .exclude(id__in=linked)
        .order_by("first_name", "last_name")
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
      (hora local da oficina); sem horário definido não há restrição de horas.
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
