from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Utilizadores, vínculos a empresas (Membership), autenticação e perfis."""

    name = "apps.accounts"
    label = "accounts"
    verbose_name = "Contas"

    def ready(self) -> None:
        from apps.subscriptions.models import LimitKey
        from apps.subscriptions.usage import register_usage_provider

        from . import schema  # noqa: F401 — regista a extensão OpenAPI do JWT
        from .selectors import count_staff_users

        # O limite de utilizadores do plano conta apenas a equipa activa
        # (clientes do portal não contam).
        register_usage_provider(LimitKey.USERS, count_staff_users)
