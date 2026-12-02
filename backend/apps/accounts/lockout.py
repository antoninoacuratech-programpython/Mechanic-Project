"""Bloqueio temporário após tentativas de login falhadas (RF-ACC-09).

5 falhas em 15 minutos para o mesmo par (e-mail, IP) → bloqueio de 15
minutos. Guardado na cache (Redis em produção). O e-mail entra na chave
apenas como hash, para não ficar em claro na cache.
"""

import hashlib

from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from apps.core.exceptions import DomainError

from .models import normalize_email


def _key(email: str, ip: str | None) -> str:
    digest = hashlib.sha256(f"{normalize_email(email)}|{ip or '-'}".encode()).hexdigest()
    return f"login-failures:{digest}"


def ensure_not_locked(email: str, ip: str | None) -> None:
    if cache.get(_key(email, ip), 0) >= settings.LOGIN_MAX_FAILURES:
        raise DomainError(
            "Demasiadas tentativas falhadas. Aguarde 15 minutos e tente novamente.",
            code="LOGIN_LOCKED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


def register_failure(email: str, ip: str | None) -> None:
    key = _key(email, ip)
    # add() só cria se não existir: a janela de 15 min começa na primeira falha.
    cache.add(key, 0, timeout=settings.LOGIN_LOCKOUT_SECONDS)
    try:
        cache.incr(key)
    except ValueError:  # expirou entre add() e incr()
        cache.set(key, 1, timeout=settings.LOGIN_LOCKOUT_SECONDS)


def reset(email: str, ip: str | None) -> None:
    cache.delete(_key(email, ip))
