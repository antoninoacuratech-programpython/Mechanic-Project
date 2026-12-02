"""Permissões DRF baseadas no registo RBAC (06_SECURITY.md §5)."""

from django.core.exceptions import ImproperlyConfigured
from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from . import permissions_registry


class RolePermission(BasePermission):
    """Exige a permissão declarada pela view para a acção em curso.

    A view declara `permission_map = {"list": "customers.view", ...}`. Uma acção
    sem entrada no mapa é um erro de configuração (falha em vez de permitir).
    """

    message = "Não tem permissão para realizar esta operação."

    def has_permission(self, request: Request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False

        action = getattr(view, "action", None)
        if action is None and not hasattr(view, request.method.lower()):
            # Método sem handler: deixa o DRF responder 405 (não é falta de permissão).
            return True
        action = action or request.method.lower()
        permission_map: dict[str, str] = getattr(view, "permission_map", {})
        if action not in permission_map:
            raise ImproperlyConfigured(
                f"{type(view).__name__}: acção '{action}' sem permissão em permission_map."
            )
        return permissions_registry.has_permission(request.user.role, permission_map[action])
