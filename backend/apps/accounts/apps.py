from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Utilizadores, perfis (Administrador, Recepcionista, Mecânico) e autenticação."""

    name = "apps.accounts"
    label = "accounts"
    verbose_name = "Contas"

    def ready(self) -> None:
        from . import schema  # noqa: F401 — regista a extensão OpenAPI do JWT
