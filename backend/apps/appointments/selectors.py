"""Consultas de agendamentos com âmbito de perfil (matriz 02 §3)."""

from datetime import datetime

from django.db.models import QuerySet

from apps.accounts.models import Role, User
from apps.mechanics.models import Mechanic

from .models import BLOCKING_STATUSES, Appointment


def appointments_for_user(user: User) -> QuerySet[Appointment]:
    """Todos os agendamentos; o Mecânico vê apenas os que lhe estão atribuídos (L(p))."""
    queryset = Appointment.objects.all()
    if user.role == Role.MECHANIC:
        queryset = queryset.filter(assigned_mechanic__user_id=user.pk)
    return queryset.select_related(
        "customer", "vehicle", "assigned_mechanic", "created_by", "diagnostic"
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
