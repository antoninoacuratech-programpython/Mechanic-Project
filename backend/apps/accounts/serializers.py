"""Serializers de autenticação e sessão (entrada e saída separadas)."""

from rest_framework import serializers

from apps.tenants.models import Tenant

from .models import STAFF_ROLE_CHOICES, Invitation, Membership, User
from .tokens import ClientType


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)
    client = serializers.ChoiceField(
        choices=ClientType.choices,
        default=ClientType.WEB,
        help_text="'web': refresh em cookie HttpOnly. 'mobile': refresh no corpo da resposta.",
    )


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField(
        required=False,
        help_text="Obrigatório no mobile. Na Web é lido do cookie HttpOnly.",
    )


class SelectTenantSerializer(serializers.Serializer):
    membership_id = serializers.UUIDField()


class TenantSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ["id", "trade_name", "slug", "status"]


class MembershipSummarySerializer(serializers.ModelSerializer):
    role_label = serializers.CharField(source="get_role_display")
    tenant = TenantSummarySerializer()
    available = serializers.BooleanField(
        source="tenant.is_operational", help_text="Falso se a empresa estiver suspensa."
    )

    class Meta:
        model = Membership
        fields = ["id", "role", "role_label", "all_workshops", "tenant", "available"]


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "full_name", "is_platform_admin"]


class SessionSerializer(serializers.Serializer):
    user = UserSummarySerializer()
    active_membership = MembershipSummarySerializer(allow_null=True)
    memberships = MembershipSummarySerializer(many=True)
    requires_tenant_selection = serializers.BooleanField(
        help_text="Verdadeiro quando o utilizador tem várias empresas e ainda não escolheu."
    )
    permissions = serializers.ListField(
        child=serializers.CharField(),
        help_text=(
            "Códigos RBAC da empresa activa (ex.: 'workshops.manage'). Servem apenas para "
            "adaptar a interface: o backend verifica sempre cada pedido."
        ),
    )


class TokenResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    access_expires_at = serializers.DateTimeField()
    refresh = serializers.CharField(
        required=False, help_text="Apenas para client='mobile'. Na Web vai em cookie HttpOnly."
    )
    session = SessionSerializer()

class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(trim_whitespace=False, write_only=True)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False, write_only=True)
    new_password = serializers.CharField(trim_whitespace=False, write_only=True)





class InvitationSerializer(serializers.ModelSerializer):
    role_label = serializers.CharField(source="get_role_display", read_only=True)
    status = serializers.CharField(read_only=True)
    invited_by = serializers.EmailField(source="invited_by.email", read_only=True, default=None)

    class Meta:
        model = Invitation
        fields = [
            "id",
            "email",
            "role",
            "role_label",
            "all_workshops",
            "status",
            "expires_at",
            "invited_by",
            "accepted_at",
            "revoked_at",
            "created_at",
        ]
        read_only_fields = fields


class CreatedInvitationSerializer(InvitationSerializer):
    """Resposta à criação. `dev_invite_link` só tem valor com DEBUG activo
    (desenvolvimento sem servidor de e-mail); em produção é sempre nulo."""

    dev_invite_link = serializers.SerializerMethodField()

    class Meta(InvitationSerializer.Meta):
        fields = [*InvitationSerializer.Meta.fields, "dev_invite_link"]
        read_only_fields = fields

    def get_dev_invite_link(self, invitation: Invitation) -> str | None:
        return getattr(invitation, "dev_link", None)


class InviteOwnerSerializer(serializers.Serializer):
    email = serializers.EmailField()


class InvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=STAFF_ROLE_CHOICES)
    all_workshops = serializers.BooleanField(required=False)


class InvitationPreviewSerializer(serializers.Serializer):
    company = serializers.CharField()
    email = serializers.EmailField()
    role = serializers.CharField()
    role_label = serializers.CharField()
    has_account = serializers.BooleanField(
        help_text="Verdadeiro se o e-mail já tem conta: aceitar exige a palavra-passe actual."
    )


class AcceptInvitationSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    client = serializers.ChoiceField(choices=ClientType.choices, default=ClientType.WEB)


class TeamMemberSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)
    role_label = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "user", "role", "role_label", "all_workshops", "is_active", "created_at"]
        read_only_fields = fields


class TeamMemberUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=STAFF_ROLE_CHOICES, required=False)
    all_workshops = serializers.BooleanField(required=False)
