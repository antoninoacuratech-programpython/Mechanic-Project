from django.apps import AppConfig


class FilesConfig(AppConfig):
    """Ficheiros da empresa (ADR-0010). Fica acima de `tenants`/`subscriptions`:
    `core` não pode depender de `tenants` (ADR-0016)."""

    name = "apps.files"
    label = "files"
    verbose_name = "Ficheiros"

    def ready(self) -> None:
        from apps.subscriptions.models import LimitKey
        from apps.subscriptions.usage import register_usage_provider

        from .selectors import storage_used_mb

        register_usage_provider(LimitKey.STORAGE_MB, storage_used_mb)
