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
    if request is None:
        return None
    # Atrás do Nginx (produção) o IP real vem em X-Forwarded-For; o proxy é
    # configurado para substituir (não acrescentar) este cabeçalho.
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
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
    tenant=None,
    entity=None,
    changes: dict[str, Any] | None = None,
) -> AuditLog:
    """Regista uma operação crítica.

    - `actor`: utilizador que executou (por omissão, `request.user` autenticado);
    - `tenant`: empresa afectada (por omissão, `request.tenant`);
    - `entity`: instância de modelo afectada (tipo e id são extraídos).
    """
    if actor is None and request is not None:
        user = getattr(request, "user", None)
        actor = user if getattr(user, "is_authenticated", False) else None
    if tenant is None and request is not None:
        tenant = getattr(request, "tenant", None)

    entity_type = entity_id = ""
    if entity is not None:
        entity_type = f"{entity._meta.app_label}.{entity._meta.model_name}"
        entity_id = str(entity.pk)

    user_agent = request.META.get("HTTP_USER_AGENT", "")[:255] if request is not None else ""
    return AuditLog.objects.create(
        tenant_id=getattr(tenant, "pk", None),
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
