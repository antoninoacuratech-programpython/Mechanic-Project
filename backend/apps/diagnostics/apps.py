from django.apps import AppConfig


class DiagnosticsConfig(AppConfig):
    """Diagnósticos: recepção técnica, checklist, problemas, recomendações, fotos (RF-DIA)."""

    name = "apps.diagnostics"
    label = "diagnostics"
    verbose_name = "Diagnósticos"

    def ready(self) -> None:
        from . import signals  # noqa: F401
