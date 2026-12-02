from django.apps import AppConfig


class WorkshopsConfig(AppConfig):
    """Oficinas (filiais), acesso por oficina e configurações da empresa."""

    name = "apps.workshops"
    label = "workshops"
    verbose_name = "Oficinas"

    def ready(self) -> None:
        from apps.subscriptions.models import LimitKey
        from apps.subscriptions.usage import register_usage_provider

        from .selectors import count_active_workshops

        register_usage_provider(LimitKey.WORKSHOPS, count_active_workshops)
