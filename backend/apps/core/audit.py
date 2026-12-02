"""Escrita de registos de auditoria (06_SECURITY.md §6).

Chamado pelos services nas operações críticas. Nunca guarda palavras-passe,
tokens nem outros segredos em `changes`.
"""

import logging
from typing import Any

from .middleware import get_request_id
from .models import AuditLog

logger = logging.getLogger(__name__)

_SENSITIVE_KEYS = {"password", "new_password", "current_password", "token", "refresh", "access"}


def client_ip(request) -> str | None:
    """IP real do cliente, à prova de cabeçalhos forjados.

    O X-Forwarded-For é controlado pelo cliente: cada proxy *acrescenta* o IP que
    viu à direita. Só se confia nos últimos `TRUSTED_PROXY_COUNT` saltos (os nossos
    proxies); sem proxies configurados usa-se o REMOTE_ADDR e o cabeçalho é ignorado.
    Assim, mudar o X-Forwarded-For não contorna o bloqueio de login.
    """
    if request is None:
        return None
    from django.conf import settings

    trusted = getattr(settings, "TRUSTED_PROXY_COUNT", 0)
    remote = request.META.get("REMOTE_ADDR")
    if trusted <= 0:
        return remote or None
    hops = [h.strip() for h in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if h.strip()]
    # Com N proxies de confiança, o IP do cliente é o N-ésimo a contar da direita.
    ip = hops[-trusted] if len(hops) >= trusted else remote
    return ip or None


def _clean(changes: dict[str, Any] | None) -> dict[str, Any]:
    if not changes:
        return {}
    return {key: ("***" if key in _SENSITIVE_KEYS else value) for key, value in changes.items()}


def audit(
    action: str,
    *,
    request=None,
    actor=None,
    entity=None,
    changes: dict[str, Any] | None = None,
) -> AuditLog:
    """Regista uma operação crítica.

    - `actor`: utilizador que executou (por omissão, `request.user` autenticado);
    - `entity`: instância de modelo afectada (tipo e id são extraídos).
    """
    if actor is None and request is not None:
        user = getattr(request, "user", None)
        actor = user if getattr(user, "is_authenticated", False) else None

    entity_type = entity_id = ""
    if entity is not None:
        entity_type = f"{entity._meta.app_label}.{entity._meta.model_name}"
        entity_id = str(entity.pk)

    user_agent = request.META.get("HTTP_USER_AGENT", "")[:255] if request is not None else ""
    return AuditLog.objects.create(
        actor_id=getattr(actor, "pk", None),
        actor_email=getattr(actor, "email", "") or "",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        changes=_clean(changes),
        ip_address=client_ip(request),
        user_agent=user_agent,
        request_id=get_request_id() if request is not None else "",
    )
