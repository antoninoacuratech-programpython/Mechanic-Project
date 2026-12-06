from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from . import services
from .models import Role, User
from .serializers import (
    TeamMemberCreateSerializer,
    TeamMemberSerializer,
    TeamMemberUpdateSerializer,
)
from .viewsets import ScopedViewSet

TAG = "Equipa"
_VIEW = "Permissão: users.view (Administrador)."
_MANAGE = "Permissão: users.manage (Administrador)."
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED"),
    404: OpenApiResponse(description="NOT_FOUND"),
}


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar equipa",
        description=f"{_VIEW} Filtro opcional `role` (ADMIN, RECEPTIONIST, MECHANIC).",
        parameters=[OpenApiParameter("role", str, enum=Role.values)],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de utilizador", description=_VIEW),
)
class TeamMemberViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    """Utilizadores da oficina: Administradores, Recepcionistas e Mecânicos."""

    serializer_class = TeamMemberSerializer
    search_fields = ["email", "first_name", "last_name"]
    ordering_fields = ["created_at", "role"]
    ordering = ["first_name", "email"]
    permission_map = {
        "list": "users.view",
        "retrieve": "users.view",
        "create": "users.manage",
        "partial_update": "users.manage",
        "deactivate": "users.manage",
        "activate": "users.manage",
    }

    def scoped_queryset(self, user):
        queryset = User.objects.all()
        role = self.request.query_params.get("role")
        if role in Role.values:
            queryset = queryset.filter(role=role)
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Criar utilizador",
        description=(f"{_MANAGE} Cria o acesso de imediato (sem convite). 409 USER_EMAIL_EXISTS."),
        request=TeamMemberCreateSerializer,
        responses={201: TeamMemberSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = TeamMemberCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        member = services.create_member(**data.validated_data, actor=request.user, request=request)
        return Response(TeamMemberSerializer(member).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Alterar utilizador",
        description=(
            f"{_MANAGE} Nome, telefone, perfil e (opcionalmente) nova palavra-passe. "
            "409 LAST_ADMIN, 409 SELF_MODIFICATION."
        ),
        request=TeamMemberUpdateSerializer,
        responses={200: TeamMemberSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        data = TeamMemberUpdateSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        member = services.update_member(
            actor=request.user, target=self.get_object(), request=request, **data.validated_data
        )
        return Response(TeamMemberSerializer(member).data)

    @extend_schema(
        tags=[TAG],
        summary="Desactivar utilizador",
        description=(
            f"{_MANAGE} As sessões do utilizador terminam de imediato. 409 LAST_ADMIN, "
            "409 SELF_MODIFICATION."
        ),
        request=None,
        responses={200: TeamMemberSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk=None) -> Response:
        member = services.set_member_active(
            actor=request.user, target=self.get_object(), active=False, request=request
        )
        return Response(TeamMemberSerializer(member).data)

    @extend_schema(
        tags=[TAG],
        summary="Reactivar utilizador",
        description=_MANAGE,
        request=None,
        responses={200: TeamMemberSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def activate(self, request: Request, pk=None) -> Response:
        member = services.set_member_active(
            actor=request.user, target=self.get_object(), active=True, request=request
        )
        return Response(TeamMemberSerializer(member).data)
