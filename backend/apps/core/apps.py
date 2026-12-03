from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Infra-estrutura comum: identificação de pedidos, erros, saúde."""

    name = "apps.core"
    label = "core"
    verbose_name = "Núcleo"
