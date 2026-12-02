"""Verificações de saúde das dependências (09_DEPLOYMENT.md §6)."""

import logging
from typing import Literal

import redis
from django.conf import settings
from django.db import connection

logger = logging.getLogger(__name__)

# "not_configured": dependência opcional ausente (Redis no modo local, ADR-0015).
# Não torna o sistema indisponível.
ComponentStatus = Literal["ok", "unavailable", "not_configured"]
COMPONENT_STATUSES = ("ok", "unavailable", "not_configured")


def check_database() -> ComponentStatus:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Verificação de saúde: base de dados indisponível")
        return "unavailable"
    return "ok"


def check_redis() -> ComponentStatus:
    if not settings.REDIS_URL:
        return "not_configured"
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2
        )
        client.ping()
    except Exception:
        logger.exception("Verificação de saúde: Redis indisponível")
        return "unavailable"
    return "ok"


def readiness() -> dict[str, ComponentStatus]:
    return {"database": check_database(), "redis": check_redis()}


def is_ready(components: dict[str, ComponentStatus]) -> bool:
    return all(value != "unavailable" for value in components.values())
