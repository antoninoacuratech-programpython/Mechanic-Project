"""Bloqueio temporário após tentativas de login falhadas (RF-ACC-09).

Dois contadores na cache (Redis em produção), ambos com janela de 15 minutos:

- por (e-mail, IP): 5 falhas → bloqueio desse par (protege o utilizador legítimo
  de outros IPs);
- só por e-mail: `LOGIN_MAX_FAILURES_PER_ACCOUNT` falhas vindas de *qualquer* IP →
  bloqueio da conta. Fecha o ataque distribuído (muitos IPs a tentar a mesma conta).

O e-mail entra na chave apenas como hash, para não ficar em claro na cache.
"""

import hashlib

from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from apps.core.exceptions import DomainError

from .models import normalize_email


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _pair_key(email: str, ip: str | None) -> str:
    return f"login-failures:{_digest(f'{normalize_email(email)}|{ip or "-"}')}"


def _account_key(email: str) -> str:
    return f"login-failures-account:{_digest(normalize_email(email))}"


def _locked_error() -> DomainError:
    return DomainError(
        "Demasiadas tentativas falhadas. Aguarde 15 minutos e tente novamente.",
        code="LOGIN_LOCKED",
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
    )


def ensure_not_locked(email: str, ip: str | None) -> None:
    counts = cache.get_many([_pair_key(email, ip), _account_key(email)])
    if counts.get(_pair_key(email, ip), 0) >= settings.LOGIN_MAX_FAILURES:
        raise _locked_error()
    if counts.get(_account_key(email), 0) >= settings.LOGIN_MAX_FAILURES_PER_ACCOUNT:
        raise _locked_error()


def _increment(key: str) -> None:
    # add() só cria se não existir: a janela de 15 min começa na primeira falha.
    cache.add(key, 0, timeout=settings.LOGIN_LOCKOUT_SECONDS)
    try:
        cache.incr(key)
    except ValueError:  # expirou entre add() e incr()
        cache.set(key, 1, timeout=settings.LOGIN_LOCKOUT_SECONDS)


def register_failure(email: str, ip: str | None) -> None:
    _increment(_pair_key(email, ip))
    _increment(_account_key(email))


def reset(email: str, ip: str | None) -> None:
    cache.delete_many([_pair_key(email, ip), _account_key(email)])
