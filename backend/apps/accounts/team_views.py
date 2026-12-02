from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsPlatformAdmin
from apps.tenants.models import Tenant

from . import services
from .models import Invitation, Membership, Role
from .serializers import (
    CreatedInvitationSerializer,
    InvitationCreateSerializer,
    InvitationSerializer,
    InviteOwnerSerializer,
    TeamMemberSerializer,
    TeamMemberUpdateSerializer,
)
from .viewsets import TenantScopedViewSet

TAG = "Equipa"
_VIEW = "Permissão: users.view (Proprietário, Administrador)."
_MANAGE = (
    "Permissão: users.manage (Proprietário, Administrador). Só se gerem perfis abaixo do "
    "próprio (o Proprietário gere todos). 403 ROLE_NOT_ALLOWED."
)
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED | TENANT_REQUIRED | ROLE_NOT_ALLOWED"),
    404: OpenApiResponse(description="NOT_FOUND (inclui registos de outras empresas)"),
}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Listar equipa", description=_VIEW),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de membro", description=_VIEW),
)
class TeamMemberViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    """Membros da equipa (memberships de perfis de equipa). Clientes: Fase 6."""

    serializer_class = TeamMemberSerializer
    search_fields = ["user__email", "user__first_name", "user__last_name"]
    ordering_fields = ["created_at", "role"]
    ordering = ["user__first_name", "user__email"]
    permission_map = {
        "list": "users.view",
        "retrieve": "users.view",
        "partial_update": "users.manage",
        "deactivate": "users.manage",
        "activate": "users.manage",
    }

    def scoped_queryset(self, tenant, membership):
        return (
            Membership.objects.filter(tenant=tenant)
            .exclude(role=Role.CUSTOMER)
            .select_related("user")
        )

    @extend_schema(
        tags=[TAG],
        summary="Alterar perfil / acesso global",
        description=f"{_MANAGE} 409 LAST_OWNER ao despromover o último Proprietário.",
        request=TeamMemberUpdateSerializer,
        responses={200: TeamMemberSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        data = TeamMemberUpdateSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        member = services.change_member(
            actor=self.membership, target=self.get_object(), request=request, **data.validated_data
        )
        return Response(TeamMemberSerializer(member).data)

    @extend_schema(
        tags=[TAG],
        summary="Desactivar membro",
        description=(
            f"{_MANAGE} A sessão do membro termina de imediato. 409 LAST_OWNER, "
            "409 SELF_MODIFICATION."
        ),
        request=None,
        responses={200: TeamMemberSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk=None) -> Response:
        member = services.set_member_active(
            actor=self.membership, target=self.get_object(), active=False, request=request
        )
        return Response(TeamMemberSerializer(member).data)

    @extend_schema(
        tags=[TAG],
        summary="Reactivar membro",
        description=f"{_MANAGE} Sujeito ao limite de utilizadores do plano.",
        request=None,
        responses={200: TeamMemberSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def activate(self, request: Request, pk=None) -> Response:
        member = services.set_member_active(
            actor=self.membership, target=self.get_object(), active=True, request=request
        )
        return Response(TeamMemberSerializer(member).data)


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Listar convites", description=_VIEW),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de convite", description=_VIEW),
)
class InvitationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = InvitationSerializer
    search_fields = ["email"]
    ordering_fields = ["created_at", "expires_at"]
    permission_map = {
        "list": "users.view",
        "retrieve": "users.view",
        "create": "users.manage",
        "revoke": "users.manage",
    }

    def scoped_queryset(self, tenant, membership):
        return Invitation.objects.filter(tenant=tenant).select_related("invited_by")

    @extend_schema(
        tags=[TAG],
        summary="Convidar para a equipa",
        description=(
            f"{_MANAGE} Envia e-mail com endereço válido 72 h. Um novo convite para o mesmo "
            "e-mail substitui o pendente. Erros: 409 ALREADY_MEMBER, 409 STAFF_MEMBERSHIP_EXISTS, "
            "403 PLAN_LIMIT_REACHED."
        ),
        request=InvitationCreateSerializer,
        responses={201: CreatedInvitationSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = InvitationCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invitation = services.invite(actor=self.membership, request=request, **data.validated_data)
        return Response(
            CreatedInvitationSerializer(invitation).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(
        tags=[TAG],
        summary="Revogar convite",
        description=f"{_MANAGE} 409 INVITATION_NOT_PENDING.",
        request=None,
        responses={200: InvitationSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def revoke(self, request: Request, pk=None) -> Response:
        invitation = services.revoke_invitation(invitation=self.get_object(), request=request)
        return Response(InvitationSerializer(invitation).data)


class PlatformOwnerInviteView(APIView):
    """Convite do primeiro Proprietário de uma empresa (Super Administrador).

    Fica em `accounts` (e não em `subscriptions`, onde está a restante consola da
    plataforma) porque cria convites — ADR-0016: `subscriptions` não depende de
    `accounts`.
    """

    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(
        tags=["Plataforma"],
        summary="Convidar o Proprietário da empresa",
        description=(
            "Apenas Super Administrador. Envia o convite de Proprietário (72 h). "
            "Erros: 409 ALREADY_MEMBER, 409 STAFF_MEMBERSHIP_EXISTS, 403 TENANT_SUSPENDED, "
            "403 PLAN_LIMIT_REACHED."
        ),
        request=InviteOwnerSerializer,
        responses={201: CreatedInvitationSerializer, 404: OpenApiResponse(description="NOT_FOUND")},
    )
    def post(self, request: Request, tenant_id) -> Response:
        tenant = get_object_or_404(Tenant, pk=tenant_id)
        data = InviteOwnerSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invitation = services.invite_owner(
            tenant=tenant, email=data.validated_data["email"], inviter=request.user, request=request
        )
        return Response(
            CreatedInvitationSerializer(invitation).data, status=status.HTTP_201_CREATED
        )
