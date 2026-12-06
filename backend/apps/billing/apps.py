from django.apps import AppConfig


class BillingConfig(AppConfig):
    """Facturação interna e caixa: documentos de cobrança, pagamentos, recibos e dívidas."""

    name = "apps.billing"
    label = "billing"
    verbose_name = "Facturação e caixa"
