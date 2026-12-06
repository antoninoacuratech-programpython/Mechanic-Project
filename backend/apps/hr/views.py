from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.viewsets import ScopedViewSet

from . import services
from .models import Compensation
from .serializers import (
    CompensationSerializer,
    CompensationWriteSerializer,
    PayrollSerializer,
    StaffSerializer,
)

TAG = "Recursos humanos"


def _month(value: str | None) -> tuple[int, int]:
    """`AAAA-MM` → (ano, mês); mês corrente se vazio ou inválido."""
    try:
        year, month = (int(p) for p in (value or "").split("-"))
        if 1 <= month <= 12 and 2000 <= year <= 2100:
            return year, month
    except ValueError:
        pass
    today = timezone.localdate()
    return today.year, today.month


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Histórico de remunerações",
        description="Permissão: hr.view. Filtros `user`, `mechanic`.",
        parameters=[OpenApiParameter(n, str, required=False) for n in ("user", "mechanic")],
    ),
)
class CompensationViewSet(mixins.ListModelMixin, ScopedViewSet):
    serializer_class = CompensationSerializer
    permission_map = {
        "list": "hr.view",
        "staff": "hr.view",
        "payroll": "hr.view",
        "create": "hr.manage",
    }

    def scoped_queryset(self, user):
        queryset = Compensation.objects.select_related("user", "mechanic", "created_by")
        params = self.request.query_params
        if params.get("user"):
            queryset = queryset.filter(user_id=params["user"])
        if params.get("mechanic"):
            queryset = queryset.filter(mechanic_id=params["mechanic"])
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Nova condição de remuneração",
        description=(
            "Permissão: hr.manage. `user` ou `mechanic` (mecânico sem acesso), `base_salary`, "
            "`commission_rate` (% sobre a mão-de-obra), `valid_from`. Não se editam registos: "
            "cada alteração é um registo novo. 409 COMPENSATION_DATE_EXISTS."
        ),
        request=CompensationWriteSerializer,
        responses={201: CompensationSerializer},
    )
    def create(self, request: Request) -> Response:
        data = CompensationWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        comp = services.add_compensation(actor=request.user, request=request, **data.validated_data)
        return Response(CompensationSerializer(comp).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Colaboradores e remuneração em vigor",
        description="Permissão: hr.view.",
        responses={200: StaffSerializer(many=True)},
    )
    @action(detail=False, methods=["get"])
    def staff(self, request: Request) -> Response:
        return Response(StaffSerializer(services.staff(), many=True).data)

    @extend_schema(
        tags=[TAG],
        summary="Folha do mês (salário base + comissões)",
        description=(
            "Permissão: hr.view. `month` (AAAA-MM; mês corrente por omissão). A comissão é a "
            "percentagem sobre a mão-de-obra sem IVA das OS entregues no mês, repartida pelo "
            "tempo trabalhado de cada mecânico."
        ),
        parameters=[OpenApiParameter("month", str, required=False)],
        responses={200: PayrollSerializer},
    )
    @action(detail=False, methods=["get"])
    def payroll(self, request: Request) -> Response:
        year, month = _month(request.query_params.get("month"))
        return Response(PayrollSerializer(services.payroll(year, month)).data)
