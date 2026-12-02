from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import permissions_registry
from apps.accounts.permissions import RolePermission
from apps.core.audit import audit
from apps.core.models import Oficina

from . import selectors
from .serializers import OficinaSerializer, PanelSerializer


class OficinaView(APIView):
    """Dados da oficina (nome, NIF, contactos, IVA, regras de estoque e orçamento)."""

    permission_classes = [IsAuthenticated, RolePermission]
    permission_map = {"get": "oficina.view", "patch": "oficina.change"}

    @extend_schema(responses=OficinaSerializer, tags=["oficina"])
    def get(self, request: Request) -> Response:
        return Response(OficinaSerializer(Oficina.get()).data)

    @extend_schema(request=OficinaSerializer, responses=OficinaSerializer, tags=["oficina"])
    def patch(self, request: Request) -> Response:
        serializer = OficinaSerializer(Oficina.get(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "oficina.updated",
            request=request,
            entity=serializer.instance,
            changes={"fields": sorted(serializer.validated_data)},
        )
        return Response(serializer.data)


PANELS = {
    "admin": "dashboard.admin",
    "reception": "dashboard.reception",
    "mechanic": "dashboard.mechanic",
}


class PanelView(APIView):
    """Indicadores de um painel. `admin` só Administrador; `reception` e `mechanic`
    também para o respectivo perfil (o Mecânico vê apenas o seu trabalho)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("panel", str, OpenApiParameter.PATH, enum=list(PANELS))],
        responses=PanelSerializer,
        tags=["painel"],
    )
    def get(self, request: Request, panel: str) -> Response:
        code = PANELS.get(panel)
        if code is None:
            raise NotFound("Painel desconhecido.")
        if not permissions_registry.has_permission(request.user.role, code):
            raise PermissionDenied("Não tem acesso a este painel.")
        if panel == "admin":
            data = selectors.admin_panel()
        elif panel == "reception":
            data = selectors.reception_panel()
        else:
            data = selectors.mechanic_panel(request.user)
        return Response(PanelSerializer(data).data)
