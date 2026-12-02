"""Endpoints da própria empresa: dados, configurações e assinatura.

Ficam em `workshops` ("oficinas, filiais e configurações") porque precisam
do RBAC de `accounts` e dos dados de `subscriptions` — ver ADR-0016.
A empresa é sempre a empresa activa da sessão: não há identificador na URL.
"""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import RolePermission
from apps.subscriptions import services as subscription_services
from apps.subscriptions.serializers import SubscriptionWithUsageSerializer
from apps.tenants import services as tenant_services
from apps.tenants.models import Tenant, TenantSettings

TAG = "Empresa"
_DENIED = {403: OpenApiResponse(description="PERMISSION_DENIED | TENANT_REQUIRED")}


class TenantSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantSettings
        fields = [
            "currency",
            "timezone",
            "locale",
            "default_vat_rate",
            "allow_negative_stock",
            "quote_validity_days",
        ]
        read_only_fields = ["currency", "locale"]


class CompanySerializer(serializers.ModelSerializer):
    settings = TenantSettingsSerializer()
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Tenant
        fields = [
            "id",
            "legal_name",
            "trade_name",
            "nif",
            "slug",
            "status",
            "status_label",
            "email",
            "phone",
            "settings",
        ]
        read_only_fields = ["id", "nif", "slug", "status", "status_label"]


class CompanyUpdateSerializer(serializers.Serializer):
    legal_name = serializers.CharField(max_length=200, required=False)
    trade_name = serializers.CharField(max_length=200, required=False)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    settings = TenantSettingsSerializer(required=False, partial=True)


class CompanyView(APIView):
    permission_classes = [IsAuthenticated, RolePermission]
    permission_map = {"get": "tenant.view", "patch": "tenant.change"}

    @extend_schema(
        tags=[TAG],
        summary="Dados da empresa activa",
        description="Permissão: tenant.view (toda a equipa).",
        responses={200: CompanySerializer, **_DENIED},
    )
    def get(self, request: Request) -> Response:
        return Response(CompanySerializer(request.tenant).data)

    @extend_schema(
        tags=[TAG],
        summary="Editar dados e configurações da empresa",
        description=(
            "Permissão: tenant.change (Proprietário, Administrador). NIF, estado e plano não "
            "são editáveis aqui. A taxa de IVA é configurada pela empresa (ADR-0008)."
        ),
        request=CompanyUpdateSerializer,
        responses={200: CompanySerializer, **_DENIED},
    )
    def patch(self, request: Request) -> Response:
        data = CompanyUpdateSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        settings = values.pop("settings", {})
        tenant = tenant_services.update_company(
            tenant=request.tenant, profile=values, settings=settings, request=request
        )
        return Response(CompanySerializer(tenant).data)


class CompanySubscriptionView(APIView):
    permission_classes = [IsAuthenticated, RolePermission]
    permission_map = {"get": "subscription.view"}

    @extend_schema(
        tags=[TAG],
        summary="Assinatura da empresa activa",
        description=(
            "Permissão: subscription.view (Proprietário, Administrador). Plano, estado, "
            "datas e utilização actual face aos limites."
        ),
        responses={200: SubscriptionWithUsageSerializer, **_DENIED},
    )
    def get(self, request: Request) -> Response:
        subscription = subscription_services.get_subscription(request.tenant)
        return Response(SubscriptionWithUsageSerializer(subscription).data)
