from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, serializers, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services as account_services
from apps.accounts.models import Membership, Role
from apps.accounts.permissions import RolePermission
from apps.accounts.viewsets import TenantScopedViewSet
from apps.core.exceptions import DomainError
from apps.core.fields import TenantScopedRelatedField

from . import selectors, services
from .models import Workshop
from .serializers import WorkshopSerializer, WorkshopWriteSerializer

TAG = "Oficinas"
_VIEW = (
    "Permissão: workshops.view (toda a equipa). Perfis sem acesso global vêem só as suas oficinas."
)
_MANAGE = "Permissão: workshops.manage (Proprietário, Administrador)."
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED | TENANT_REQUIRED"),
    404: OpenApiResponse(description="NOT_FOUND (inclui oficinas de outras empresas)"),
}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Listar oficinas", description=_VIEW),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Detalhe de oficina",
        description=_VIEW,
        responses={200: WorkshopSerializer, **_ERRORS},
    ),
)
class WorkshopViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    TenantScopedViewSet,
):
    """Oficinas da empresa activa (RF-WSH-01..04). Não há eliminação: desactiva-se."""

    serializer_class = WorkshopSerializer
    search_fields = ["name", "code", "province", "municipality"]
    ordering_fields = ["name", "code", "created_at"]
    ordering = ["name"]
    permission_map = {
        "list": "workshops.view",
        "retrieve": "workshops.view",
        "create": "workshops.manage",
        "partial_update": "workshops.manage",
        "deactivate": "workshops.manage",
        "activate": "workshops.manage",
    }

    def scoped_queryset(self, tenant, membership):
        return selectors.workshops_for_membership(tenant=tenant, membership=membership)

    @extend_schema(
        tags=[TAG],
        summary="Criar oficina",
        description=(
            f"{_MANAGE} A primeira oficina da empresa passa a ser a sede. "
            "Erros: 409 WORKSHOP_CODE_EXISTS."
        ),
        request=WorkshopWriteSerializer,
        responses={
            201: WorkshopSerializer,
            400: OpenApiResponse(description="VALIDATION_ERROR"),
            **_ERRORS,
        },
    )
    def create(self, request: Request) -> Response:
        data = WorkshopWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        workshop = services.create_workshop(
            tenant=self.tenant, request=request, **data.validated_data
        )
        return Response(WorkshopSerializer(workshop).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar oficina",
        description=f"{_MANAGE} Marcar como sede retira a marca da sede anterior.",
        request=WorkshopWriteSerializer(partial=True),
        responses={200: WorkshopSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        workshop = self.get_object()
        data = WorkshopWriteSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        workshop = services.update_workshop(
            workshop=workshop, request=request, **data.validated_data
        )
        return Response(WorkshopSerializer(workshop).data)

    @extend_schema(
        tags=[TAG],
        summary="Desactivar oficina",
        description=f"{_MANAGE} Erro 409 HEADQUARTERS_CANNOT_BE_DEACTIVATED para a sede.",
        request=None,
        responses={200: WorkshopSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk=None) -> Response:
        workshop = services.set_workshop_active(
            workshop=self.get_object(), active=False, request=request
        )
        return Response(WorkshopSerializer(workshop).data)

    @extend_schema(
        tags=[TAG],
        summary="Reactivar oficina",
        description=_MANAGE,
        request=None,
        responses={200: WorkshopSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def activate(self, request: Request, pk=None) -> Response:
        workshop = services.set_workshop_active(
            workshop=self.get_object(), active=True, request=request
        )
        return Response(WorkshopSerializer(workshop).data)


class MemberWorkshopsSerializer(serializers.Serializer):
    workshops = TenantScopedRelatedField(queryset=Workshop.objects.all(), many=True)


class MemberWorkshopsView(APIView):
    """Oficinas atribuídas a um membro da equipa (âmbito por oficina, RF-WSH-04).

    Fica em `workshops` (ADR-0016): `accounts` não conhece oficinas.
    """

    permission_classes = [IsAuthenticated, RolePermission]
    permission_map = {"get": "users.view", "put": "users.manage"}

    def _member(self, request: Request, membership_id) -> Membership:
        return get_object_or_404(
            Membership.objects.filter(tenant=request.tenant).exclude(role=Role.CUSTOMER),
            pk=membership_id,
        )

    @extend_schema(
        tags=["Equipa"],
        summary="Oficinas do membro",
        description="Permissão: users.view.",
        responses={200: WorkshopSerializer(many=True), **_ERRORS},
    )
    def get(self, request: Request, membership_id) -> Response:
        member = self._member(request, membership_id)
        workshops = Workshop.objects.filter(tenant=request.tenant, accesses__membership=member)
        return Response(WorkshopSerializer(workshops, many=True).data)

    @extend_schema(
        tags=["Equipa"],
        summary="Definir oficinas do membro",
        description=(
            "Permissão: users.manage. Substitui a lista. Só oficinas da empresa activa "
            "(UUID de outra empresa → 400). Sem efeito prático se o membro tiver acesso global."
        ),
        request=MemberWorkshopsSerializer,
        responses={200: WorkshopSerializer(many=True), **_ERRORS},
    )
    def put(self, request: Request, membership_id) -> Response:
        member = self._member(request, membership_id)
        if not account_services.can_manage_member(request.membership, member):
            raise DomainError(
                "Não pode atribuir ou gerir este perfil.",
                code="ROLE_NOT_ALLOWED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        data = MemberWorkshopsSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        workshops = data.validated_data["workshops"]
        services.set_workshop_access(membership=member, workshops=workshops, request=request)
        return Response(WorkshopSerializer(workshops, many=True).data)
