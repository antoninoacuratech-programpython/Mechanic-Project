from django.apps import AppConfig


class TenantsConfig(AppConfig):
    """Empresas assinantes (tenants), configurações e base multi-tenant."""

    name = "apps.tenants"
    label = "tenants"
    verbose_name = "Empresas"
