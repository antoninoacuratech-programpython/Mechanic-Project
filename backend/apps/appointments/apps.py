from django.apps import AppConfig


class AppointmentsConfig(AppConfig):
    """Agendamentos: calendário, conflitos e estados (RF-APP-01..05)."""

    name = "apps.appointments"
    label = "appointments"
    verbose_name = "Agendamentos"
