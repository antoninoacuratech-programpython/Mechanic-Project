from django.apps import AppConfig


class DemoConfig(AppConfig):
    """Dados de demonstração (apenas desenvolvimento). Camada mais alta: depende de todas."""

    name = "apps.demo"
    label = "demo"
    verbose_name = "Demonstração"
