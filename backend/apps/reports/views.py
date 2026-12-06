from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.viewsets import ScopedViewSet
from apps.core.models import AuditLog
from apps.mechanics.selectors import mechanic_for_user

from . import selectors
from .serializers import (
    AuditLogSerializer,
    FinancialReportSerializer,
    InventoryReportSerializer,
    OrdersReportSerializer,
    ProductivityRowSerializer,
)

TAG = "Relatórios"
_PERIOD = [
    OpenApiParameter("from", str, required=False, description="AAAA-MM-DD (início do mês)"),
    OpenApiParameter("to", str, required=False, description="AAAA-MM-DD (hoje)"),
]
MAX_DAYS = 366


def _date(value: str | None, field: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError({field: ["Data inválida (AAAA-MM-DD)."]}) from exc


def period(request: Request) -> tuple[date, date]:
    """Período do pedido: por omissão do início do mês até hoje; no máximo um ano."""
    today = timezone.localdate()
    start = _date(request.query_params.get("from"), "from") or today.replace(day=1)
    end = _date(request.query_params.get("to"), "to") or today
    if end < start:
        raise ValidationError({"to": ["O fim não pode ser anterior ao início."]})
    if end - start > timedelta(days=MAX_DAYS):
        raise ValidationError({"from": ["O período não pode passar de um ano."]})
    return start, end


class ReportViewSet(ScopedViewSet):
    """Relatórios por perfil; cada um com a sua permissão."""

    permission_map = {
        "financial": "reports.financial",
        "orders": "reports.orders",
        "productivity": "reports.productivity",
        "inventory": "reports.inventory",
    }

    def scoped_queryset(self, user):
        return AuditLog.objects.none()

    @extend_schema(
        tags=[TAG],
        summary="Relatório financeiro",
        description=(
            "Permissão: reports.financial (Direcção, Caixa). Documentos emitidos e anulados, "
            "documentos sem n.º fiscal, recebimentos por meio (líquidos de estornos), dívidas."
        ),
        parameters=_PERIOD,
        responses={200: FinancialReportSerializer},
    )
    @action(detail=False, methods=["get"])
    def financial(self, request: Request) -> Response:
        return Response(FinancialReportSerializer(selectors.financial(*period(request))).data)

    @extend_schema(
        tags=[TAG],
        summary="Relatório de serviços",
        description=(
            "Permissão: reports.orders (Direcção, Recepção, Chefe). OS abertas, concluídas, "
            "entregues e canceladas; tempo médio até concluir; orçamentos; controlo de qualidade."
        ),
        parameters=_PERIOD,
        responses={200: OrdersReportSerializer},
    )
    @action(detail=False, methods=["get"])
    def orders(self, request: Request) -> Response:
        return Response(OrdersReportSerializer(selectors.orders(*period(request))).data)

    @extend_schema(
        tags=[TAG],
        summary="Produtividade dos mecânicos",
        description=(
            "Permissão: reports.productivity (Direcção, Chefe, Mecânico). O Mecânico só vê a "
            "sua linha."
        ),
        parameters=_PERIOD,
        responses={200: ProductivityRowSerializer(many=True)},
    )
    @action(detail=False, methods=["get"])
    def productivity(self, request: Request) -> Response:
        start, end = period(request)
        mechanic = None
        if request.user.role == Role.MECHANIC:
            mechanic = mechanic_for_user(request.user)
            if mechanic is None:
                return Response([])
        rows = selectors.productivity(start, end, mechanic=mechanic)
        return Response(ProductivityRowSerializer(rows, many=True).data)

    @extend_schema(
        tags=[TAG],
        summary="Relatório de armazém",
        description=(
            "Permissão: reports.inventory (Direcção, Armazém). Valor do stock, peças abaixo do "
            "mínimo, consumo nas OS, compras recebidas e ajustes."
        ),
        parameters=_PERIOD,
        responses={200: InventoryReportSerializer},
    )
    @action(detail=False, methods=["get"])
    def inventory(self, request: Request) -> Response:
        return Response(InventoryReportSerializer(selectors.inventory(*period(request))).data)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Registos de auditoria",
        description=(
            "Permissão: audit.view (Direcção). Só leitura. Filtros `action` (começa por), "
            "`actor` (e-mail), `entity_type`, `entity_id`, `from`, `to` (AAAA-MM-DD), `search`."
        ),
        parameters=[
            OpenApiParameter(n, str, required=False)
            for n in ("action", "actor", "entity_type", "entity_id", "from", "to", "search")
        ],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Registo de auditoria"),
)
class AuditLogViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = AuditLogSerializer
    permission_map = {"list": "audit.view", "retrieve": "audit.view", "actions": "audit.view"}

    def scoped_queryset(self, user):
        queryset = AuditLog.objects.all()
        params = self.request.query_params
        if params.get("action"):
            queryset = queryset.filter(action__startswith=params["action"])
        if params.get("actor"):
            queryset = queryset.filter(actor_email__icontains=params["actor"].strip())
        if params.get("entity_type"):
            queryset = queryset.filter(entity_type=params["entity_type"])
        if params.get("entity_id"):
            queryset = queryset.filter(entity_id=params["entity_id"])
        start = _date(params.get("from"), "from")
        end = _date(params.get("to"), "to")
        if start:
            queryset = queryset.filter(created_at__date__gte=start)
        if end:
            queryset = queryset.filter(created_at__date__lte=end)
        if params.get("search"):
            term = params["search"].strip()
            queryset = queryset.filter(
                Q(action__icontains=term)
                | Q(actor_email__icontains=term)
                | Q(entity_id__icontains=term)
            )
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Acções registadas (para o filtro)",
        responses={200: {"type": "array", "items": {"type": "string"}}},
    )
    @action(detail=False, methods=["get"])
    def actions(self, request: Request) -> Response:
        names = AuditLog.objects.order_by("action").values_list("action", flat=True).distinct()
        return Response(list(names))
