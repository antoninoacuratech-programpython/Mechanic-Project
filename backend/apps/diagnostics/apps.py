from django.apps import AppConfig
from django.db.models.signals import post_migrate


class DiagnosticsConfig(AppConfig):
    """Diagnósticos: recepção técnica, checklist, problemas, recomendações, fotos (RF-DIA)."""

    name = "apps.diagnostics"
    label = "diagnostics"
    verbose_name = "Diagnósticos"

    def ready(self) -> None:
        from .signals import create_default_template

        post_migrate.connect(
            create_default_template, sender=self, dispatch_uid="diagnostics_default_template"
        )
