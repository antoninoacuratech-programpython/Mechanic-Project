from django.apps import AppConfig


class ServiceOrdersConfig(AppConfig):
    """Catálogo de serviços, orçamentos, ordens de serviço e tarefas (RF-SOR)."""

    name = "apps.service_orders"
    label = "service_orders"
    verbose_name = "Orçamentos e ordens de serviço"

    def ready(self) -> None:
        from apps.subscriptions.models import LimitKey
        from apps.subscriptions.usage import register_usage_provider

        from .selectors import count_orders_this_month

        register_usage_provider(LimitKey.ORDERS_MONTH, count_orders_this_month)
