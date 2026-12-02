"""Consola da plataforma: planos e empresas (apenas Super Administrador).

Rotas em `/api/v1/platform/`. O acesso de um Super Administrador a dados de
uma empresa será registado na auditoria (Tarefa 2.5, RF-AUD-01).
"""

from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.audit import audit
from apps.core.permissions import IsPlatformAdmin
from apps.tenants.models import Tenant

from . import services
from .models import Plan
from .serializers import (
    ActivateSerializer,
    ChangePlanSerializer,
    OnboardTenantSerializer,
    PlanSerializer,
    PlanUpdateSerializer,
    PlatformTenantSerializer,
    SubscriptionWithUsageSerializer,
)

TAG = "Plataforma"
_ACCESS = "Apenas Super Administrador da plataforma."
_DENIED = {403: OpenApiResponse(description="PERMISSION_DENIED")}


class PlatformViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Listar planos", description=_ACCESS),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de plano", description=_ACCESS),
)
class PlanViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, PlatformViewSet):
    """Planos comerciais. Não se eliminam (assinaturas referem-nos): desactivam-se."""

    queryset = Plan.objects.all()
    serializer_class = PlanSerializer
    search_fields = ["code", "name"]
    ordering_fields = ["monthly_price", "name", "created_at"]

    @extend_schema(
        tags=[TAG],
        summary="Criar plano",
        description=f"{_ACCESS} Limites vazios = ilimitado. Erro 409 PLAN_CODE_EXISTS.",
        request=PlanSerializer,
        responses={201: PlanSerializer, **_DENIED},
    )
    def create(self, request: Request) -> Response:
        data = PlanSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        plan = services.create_plan(**data.validated_data)
        return Response(PlanSerializer(plan).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar plano",
        description=f"{_ACCESS} O código é imutável. Afecta as assinaturas existentes.",
        request=PlanUpdateSerializer(partial=True),
        responses={200: PlanSerializer, **_DENIED},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        data = PlanUpdateSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        plan = services.update_plan(plan=self.get_object(), **data.validated_data)
        return Response(PlanSerializer(plan).data)


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Listar empresas", description=_ACCESS),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de empresa", description=_ACCESS),
)
class PlatformTenantViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, PlatformViewSet):
    """Empresas assinantes e respectivo ciclo comercial (UC-01, UC-19)."""

    queryset = Tenant.objects.select_related("subscription__plan")
    serializer_class = PlatformTenantSerializer
    search_fields = ["trade_name", "legal_name", "nif", "slug"]
    ordering_fields = ["trade_name", "created_at", "status"]

    def _subscription(self):
        return services.get_subscription(self.get_object())

    def _respond(self, subscription) -> Response:
        # Acções do Super Administrador sobre empresas são sempre auditadas (RF-AUD-01).
        audit(
            f"platform.tenant.{self.action}",
            request=self.request,
            tenant=subscription.tenant,
            entity=subscription,
            changes={"status": subscription.status, "plan": subscription.plan.code},
        )
        subscription.tenant.refresh_from_db()
        return Response(PlatformTenantSerializer(subscription.tenant).data)

    @extend_schema(
        tags=[TAG],
        summary="Registar empresa (adesão)",
        description=(
            f"{_ACCESS} Cria a empresa, as configurações e a assinatura (em teste, se o plano "
            "tiver dias de teste). O Proprietário é convidado depois (Tarefa 2.5). "
            "Erros: 409 TENANT_NIF_EXISTS, 409 PLAN_INACTIVE."
        ),
        request=OnboardTenantSerializer,
        responses={201: PlatformTenantSerializer, **_DENIED},
    )
    def create(self, request: Request) -> Response:
        data = OnboardTenantSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        subscription = services.onboard_tenant(**data.validated_data)
        audit(
            "platform.tenant.onboarded",
            request=request,
            tenant=subscription.tenant,
            entity=subscription,
            changes={"plan": subscription.plan.code},
        )
        return Response(
            PlatformTenantSerializer(subscription.tenant).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(
        tags=[TAG],
        summary="Assinatura e utilização",
        description=_ACCESS,
        responses={200: SubscriptionWithUsageSerializer, **_DENIED},
    )
    @action(detail=True, methods=["get"])
    def usage(self, request: Request, pk=None) -> Response:
        return Response(SubscriptionWithUsageSerializer(self._subscription()).data)

    @extend_schema(
        tags=[TAG],
        summary="Registar pagamento (activar)",
        description=f"{_ACCESS} Activa por `months` meses; renovação antecipada prolonga.",
        request=ActivateSerializer,
        responses={200: PlatformTenantSerializer, **_DENIED},
    )
    @action(detail=True, methods=["post"])
    def activate(self, request: Request, pk=None) -> Response:
        data = ActivateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return self._respond(
            services.activate_subscription(subscription=self._subscription(), **data.validated_data)
        )

    @extend_schema(
        tags=[TAG],
        summary="Suspender empresa",
        description=f"{_ACCESS} Bloqueia o acesso de imediato; os dados são preservados.",
        request=None,
        responses={200: PlatformTenantSerializer, **_DENIED},
    )
    @action(detail=True, methods=["post"])
    def suspend(self, request: Request, pk=None) -> Response:
        return self._respond(services.suspend_tenant(subscription=self._subscription()))

    @extend_schema(
        tags=[TAG],
        summary="Reactivar empresa suspensa",
        description=f"{_ACCESS} Erro 409 NOT_SUSPENDED.",
        request=None,
        responses={200: PlatformTenantSerializer, **_DENIED},
    )
    @action(detail=True, methods=["post"])
    def reactivate(self, request: Request, pk=None) -> Response:
        return self._respond(services.reactivate_tenant(subscription=self._subscription()))

    @extend_schema(
        tags=[TAG],
        summary="Cancelar assinatura",
        description=f"{_ACCESS} Bloqueia o acesso; os dados são preservados.",
        request=None,
        responses={200: PlatformTenantSerializer, **_DENIED},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk=None) -> Response:
        return self._respond(services.cancel_subscription(subscription=self._subscription()))

    @extend_schema(
        tags=[TAG],
        summary="Mudar de plano",
        description=(
            f"{_ACCESS} Recusa (409 PLAN_LIMITS_EXCEEDED) se a utilização actual exceder os "
            "limites do novo plano; `details` indica os recursos em excesso."
        ),
        request=ChangePlanSerializer,
        responses={200: PlatformTenantSerializer, **_DENIED},
    )
    @action(detail=True, methods=["post"], url_path="change-plan")
    def change_plan(self, request: Request, pk=None) -> Response:
        data = ChangePlanSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return self._respond(
            services.change_plan(
                subscription=self._subscription(), plan=data.validated_data["plan"]
            )
        )
