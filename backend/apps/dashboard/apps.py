from django.apps import AppConfig


class DashboardConfig(AppConfig):
    """Dados da oficina e painéis de indicadores por perfil (ADR-0019).

    Depende dos módulos de domínio (apenas leitura); nenhum depende dela.
    """

    name = "apps.dashboard"
    label = "dashboard"
    verbose_name = "Painel"
