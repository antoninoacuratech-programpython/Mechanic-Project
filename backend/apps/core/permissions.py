"""Permissões DRF genéricas (sem dependência de apps de domínio)."""

from rest_framework.permissions import BasePermission
from rest_framework.request import Request


class IsPlatformAdmin(BasePermission):
    """Apenas o Super Administrador da plataforma (perfil 1).

    Usa `user.is_platform_admin` por duck typing para que `core` não dependa de
    `accounts`. Os endpoints `/api/v1/platform/` usam esta permissão.
    """

    message = "Acesso reservado à administração da plataforma."

    def has_permission(self, request: Request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "is_platform_admin", False)
        )
