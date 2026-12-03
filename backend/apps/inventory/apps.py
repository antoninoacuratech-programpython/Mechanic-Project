from django.apps import AppConfig


class InventoryConfig(AppConfig):
    """Inventário: peças e stock, movimentos, contagens e ferramentas."""

    name = "apps.inventory"
    label = "inventory"
    verbose_name = "Inventário"
