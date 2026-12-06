from django.apps import AppConfig


class HrConfig(AppConfig):
    """Recursos humanos: salário base e comissão por colaborador, com histórico."""

    name = "apps.hr"
    label = "hr"
    verbose_name = "Recursos humanos"
