"""Agendamentos (RF-APP-01..05). Ciclo de vida em 02_FUNCTIONAL_ARCHITECTURE.md §5.3."""

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.customers.models import Customer
from apps.mechanics.models import Mechanic
from apps.tenants.models import TenantOwnedModel
from apps.vehicles.models import Vehicle
from apps.workshops.models import Workshop


class AppointmentStatus(models.TextChoices):
    AGENDADO = "AGENDADO", "Agendado"
    CONFIRMADO = "CONFIRMADO", "Confirmado"
    EM_ATENDIMENTO = "EM_ATENDIMENTO", "Em atendimento"
    CONCLUIDO = "CONCLUIDO", "Concluído"
    CANCELADO = "CANCELADO", "Cancelado"
    NAO_COMPARECEU = "NAO_COMPARECEU", "Não compareceu"


# Transições permitidas (§5.3). Estados finais não têm saída.
TRANSITIONS: dict[str, frozenset[str]] = {
    AppointmentStatus.AGENDADO: frozenset(
        {
            AppointmentStatus.CONFIRMADO,
            AppointmentStatus.EM_ATENDIMENTO,
            AppointmentStatus.CANCELADO,
            AppointmentStatus.NAO_COMPARECEU,
        }
    ),
    AppointmentStatus.CONFIRMADO: frozenset(
        {
            AppointmentStatus.EM_ATENDIMENTO,
            AppointmentStatus.CANCELADO,
            AppointmentStatus.NAO_COMPARECEU,
        }
    ),
    AppointmentStatus.EM_ATENDIMENTO: frozenset({AppointmentStatus.CONCLUIDO}),
    AppointmentStatus.CONCLUIDO: frozenset(),
    AppointmentStatus.CANCELADO: frozenset(),
    AppointmentStatus.NAO_COMPARECEU: frozenset(),
}

# Estados que ocupam a agenda do mecânico (contam para sobreposições).
BLOCKING_STATUSES = (
    AppointmentStatus.AGENDADO,
    AppointmentStatus.CONFIRMADO,
    AppointmentStatus.EM_ATENDIMENTO,
)
# Só se reagenda/edita enquanto o atendimento não começou.
EDITABLE_STATUSES = (AppointmentStatus.AGENDADO, AppointmentStatus.CONFIRMADO)


class Appointment(TenantOwnedModel):
    workshop = models.ForeignKey(
        Workshop, on_delete=models.PROTECT, related_name="appointments", verbose_name="oficina"
    )
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="appointments", verbose_name="cliente"
    )
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.PROTECT, related_name="appointments", verbose_name="veículo"
    )
    # Texto livre até existir o catálogo de serviços (3.6): ex. "Revisão 10 000 km".
    service = models.CharField("serviço", max_length=200)
    assigned_mechanic = models.ForeignKey(
        Mechanic,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="appointments",
        verbose_name="responsável",
    )
    start_at = models.DateTimeField("início")
    end_at = models.DateTimeField("fim")
    status = models.CharField(
        "estado",
        max_length=20,
        choices=AppointmentStatus.choices,
        default=AppointmentStatus.AGENDADO,
    )
    notes = models.TextField("observações", blank=True)
    cancel_reason = models.CharField("motivo do cancelamento", max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "agendamento"
        verbose_name_plural = "agendamentos"
        ordering = ["start_at"]
        indexes = [
            models.Index(fields=["tenant", "workshop", "start_at"]),
            models.Index(fields=["assigned_mechanic", "start_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")), name="appointments_end_after_start"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.vehicle} · {self.start_at:%Y-%m-%d %H:%M}"
