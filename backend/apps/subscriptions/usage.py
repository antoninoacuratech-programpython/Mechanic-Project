"""Registo de contadores de utilização (inversão de dependência — ADR-0016).

`subscriptions` não importa as apps que contam os recursos (accounts,
workshops...). Cada uma regista aqui, no `AppConfig.ready()`, a função que
conta a utilização actual de uma empresa.
"""

from collections.abc import Callable

from apps.tenants.models import Tenant

from .models import LimitKey

UsageProvider = Callable[[Tenant], int]

_providers: dict[LimitKey, UsageProvider] = {}


def register_usage_provider(key: LimitKey, provider: UsageProvider) -> None:
    _providers[LimitKey(key)] = provider


def usage_for(tenant: Tenant, key: LimitKey) -> int:
    provider = _providers.get(LimitKey(key))
    if provider is None:
        # Recurso ainda sem contador (ex.: OS antes da Fase 3): utilização zero.
        return 0
    return provider(tenant)


def current_usage(tenant: Tenant) -> dict[str, int]:
    return {key.value: usage_for(tenant, key) for key in LimitKey}
