"""Serializers de autenticação, sessão e equipa (entrada e saída separadas)."""

from rest_framework import serializers

from .models import Role, User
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


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "full_name"]


class SessionSerializer(serializers.Serializer):
    user = UserSummarySerializer()
    role = serializers.ChoiceField(choices=Role.choices)
    role_label = serializers.CharField()
    permissions = serializers.ListField(
        child=serializers.CharField(),
        help_text=(
            "Códigos RBAC do perfil (ex.: 'customers.manage'). Servem apenas para adaptar "
            "a interface: o backend verifica sempre cada pedido."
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


class TeamMemberSerializer(serializers.ModelSerializer):
    role_label = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "role",
            "role_label",
            "discount_limit",
            "is_active",
            "last_login",
            "created_at",
        ]
        read_only_fields = fields


class TeamMemberCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        trim_whitespace=False, write_only=True, min_length=10, max_length=128
    )
    role = serializers.ChoiceField(choices=Role.choices)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    discount_limit = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False
    )


class TeamMemberUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Role.choices, required=False)
    discount_limit = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False
    )
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    password = serializers.CharField(
        trim_whitespace=False,
        write_only=True,
        required=False,
        min_length=10,
        max_length=128,
        help_text="Nova palavra-passe (opcional). Termina as sessões do utilizador.",
    )
