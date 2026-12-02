from django.apps import AppConfig
from django.db.models.signals import post_migrate


class MechanicsConfig(AppConfig):
    """Mecânicos: perfil técnico, especialidades, horário e ausências (RF-MEC-01..03).

    Tarefas e produtividade pertencem às OS e relatórios (02 §2, ADR-0006).
    """

    name = "apps.mechanics"
    label = "mechanics"
    verbose_name = "Mecânicos"

    def ready(self) -> None:
        from .signals import create_default_specialties

        post_migrate.connect(
            create_default_specialties,
            sender=self,
            dispatch_uid="mechanics_default_specialties",
        )
