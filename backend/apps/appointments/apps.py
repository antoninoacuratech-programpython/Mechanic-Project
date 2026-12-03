from django.apps import AppConfig


class AppointmentsConfig(AppConfig):
    """Agendamentos: calendário, conflitos e estados."""

    name = "apps.appointments"
    label = "appointments"
    verbose_name = "Agendamentos"
