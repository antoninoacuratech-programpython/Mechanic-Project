from django.apps import AppConfig


class MechanicsConfig(AppConfig):
    """Mecânicos: perfil técnico, especialidades, horário e ausências (RF-MEC-01..03).

    Tarefas e produtividade pertencem às OS e relatórios (02 §2, ADR-0006).
    """

    name = "apps.mechanics"
    label = "mechanics"
    verbose_name = "Mecânicos"

    def ready(self) -> None:
        from . import signals  # noqa: F401
