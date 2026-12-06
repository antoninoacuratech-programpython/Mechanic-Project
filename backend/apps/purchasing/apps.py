from django.apps import AppConfig


class PurchasingConfig(AppConfig):
    """Compras: fornecedores, pedidos de compra (com aprovação) e recepção de mercadoria."""

    name = "apps.purchasing"
    label = "purchasing"
    verbose_name = "Compras"
