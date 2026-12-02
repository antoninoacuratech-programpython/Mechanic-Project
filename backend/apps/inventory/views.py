from decimal import Decimal

from django.db.models import DecimalField, Q, Sum
from django.db.models.functions import Coalesce
from django.utils.dateparse import parse_datetime
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, serializers, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.viewsets import TenantScopedViewSet
from apps.workshops.selectors import accessible_workshop_ids

from . import selectors, services
from .models import Part, PartCategory, StockCount, Tool
from .serializers import (
    AdjustSerializer,
    CountOpenSerializer,
    CountRecordSerializer,
    InvCategoryWriteSerializer,
    InvReasonSerializer,
    InvTransferSerializer,
    LevelSerializer,
    LevelSettingsSerializer,
    MovementSerializer,
    PartCategorySerializer,
    PartDetailSerializer,
    PartSerializer,
    PartWriteSerializer,
    ReceiveSerializer,
    StockCountDetailSerializer,
    StockCountSerializer,
    ToolSerializer,
    ToolWriteSerializer,
)

TAG = "Inventário"
_VIEW = "Permissão: inventory.view (toda a equipa; stock só das oficinas acessíveis)."
_MANAGE = "Permissão: inventory.manage (Proprietário, Administrador, Gerente)."
_ADJUST = "Permissão: inventory.adjust (Proprietário, Administrador, Gerente)."
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED | TENANT_REQUIRED"),
    404: OpenApiResponse(description="NOT_FOUND"),
}
QTY = DecimalField(max_digits=12, decimal_places=3)


class _WorkshopScope:
    """Valida que as oficinas pedidas estão ao alcance da membership."""

    def ensure_workshop(self, workshop, field="workshop"):
        if workshop.id not in accessible_workshop_ids(
            tenant=self.tenant, membership=self.membership
        ):
            raise serializers.ValidationError({field: ["Registo não encontrado."]})
        return workshop


# --- Categorias e peças -------------------------------------------------------------


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Listar categorias de peças", description=_VIEW),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de categoria"),
)
class PartCategoryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = PartCategorySerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "create": "inventory.manage",
        "partial_update": "inventory.manage",
    }

    def scoped_queryset(self, tenant, membership):
        return PartCategory.objects.filter(tenant=tenant)

    @extend_schema(
        tags=[TAG],
        summary="Criar categoria",
        description=_MANAGE,
        request=InvCategoryWriteSerializer,
        responses={201: PartCategorySerializer},
    )
    def create(self, request: Request) -> Response:
        data = InvCategoryWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        category = services.save_category(tenant=self.tenant, name=data.validated_data["name"])
        return Response(PartCategorySerializer(category).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Renomear categoria",
        description=_MANAGE,
        request=InvCategoryWriteSerializer,
        responses={200: PartCategorySerializer},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        category = self.get_object()
        data = InvCategoryWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.save_category(
            tenant=self.tenant, name=data.validated_data["name"], category=category
        )
        return Response(PartCategorySerializer(category).data)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar peças",
        description=(
            f"{_VIEW} Filtros `search` (nome, SKU, referência, marca), `category`, `is_active`. "
            "`total_quantity` soma o stock das oficinas acessíveis (ou só de `workshop`)."
        ),
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in ("category", "is_active", "workshop")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Detalhe da peça com stock por oficina",
        responses={200: PartDetailSerializer, **_ERRORS},
    ),
)
class PartViewSet(
    _WorkshopScope, mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet
):
    serializer_class = PartSerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "create": "inventory.manage",
        "partial_update": "inventory.manage",
        "level": "inventory.manage",
        "receive": "inventory.adjust",
        "adjust": "inventory.adjust",
        "transfer": "inventory.adjust",
    }

    def scoped_queryset(self, tenant, membership):
        params = self.request.query_params
        workshops = accessible_workshop_ids(tenant=tenant, membership=membership)
        if params.get("workshop"):
            workshops = {w for w in workshops if str(w) == params["workshop"]}
        queryset = (
            Part.objects.filter(tenant=tenant)
            .select_related("category")
            .annotate(
                total_quantity=Coalesce(
                    Sum("levels__quantity", filter=Q(levels__workshop_id__in=workshops)),
                    Decimal("0"),
                    output_field=QTY,
                )
            )
        )
        if params.get("category"):
            queryset = queryset.filter(category_id=params["category"])
        if params.get("is_active") in ("true", "false"):
            queryset = queryset.filter(is_active=params["is_active"] == "true")
        if params.get("search"):
            queryset = queryset.filter(selectors.part_search(params["search"]))
        return queryset

    def get_serializer_class(self):
        return PartDetailSerializer if self.action == "retrieve" else PartSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        # Detalhe e acções sobre uma peça (receive/adjust/transfer...) devolvem os níveis.
        if self.kwargs.get("pk") and not getattr(self, "swagger_fake_view", False):
            context["levels"] = selectors.with_effective_min(
                selectors.levels_for_membership(
                    tenant=self.tenant, membership=self.membership
                ).filter(part_id=self.kwargs.get("pk"))
            )
        return context

    def _detail(self, part, code=status.HTTP_200_OK) -> Response:
        self.kwargs["pk"] = str(part.pk)
        fresh = self.get_queryset().get(pk=part.pk)
        return Response(
            PartDetailSerializer(fresh, context=self.get_serializer_context()).data, status=code
        )

    @extend_schema(
        tags=[TAG],
        summary="Registar peça",
        description=f"{_MANAGE} SKU único por empresa (409 PART_SKU_EXISTS). O custo "
        "médio resulta das entradas de stock.",
        request=PartWriteSerializer,
        responses={201: PartDetailSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = PartWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        part = services.save_part(tenant=self.tenant, request=request, **data.validated_data)
        return self._detail(part, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar peça",
        description=_MANAGE,
        request=PartWriteSerializer(partial=True),
        responses={200: PartDetailSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        part = self.get_object()
        data = PartWriteSerializer(data=request.data, partial=True, context={"request": request})
        data.is_valid(raise_exception=True)
        services.save_part(tenant=self.tenant, part=part, request=request, **data.validated_data)
        return self._detail(part)

    @extend_schema(
        tags=[TAG],
        summary="Entrada de stock (stock inicial ou compra avulsa)",
        description=f"{_ADJUST} Actualiza o custo médio ponderado.",
        request=ReceiveSerializer,
        responses={200: PartDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def receive(self, request: Request, pk=None) -> Response:
        part = self.get_object()
        data = ReceiveSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = data.validated_data
        services.receive_stock(
            part=part,
            workshop=self.ensure_workshop(values["workshop"]),
            quantity=values["quantity"],
            unit_cost=values["unit_cost"],
            reason=values["reason"],
            actor=request.user,
            request=request,
        )
        return self._detail(part)

    @extend_schema(
        tags=[TAG],
        summary="Ajuste de stock (+/−)",
        description=f"{_ADJUST} Motivo obrigatório. Stock negativo: 409 "
        "INSUFFICIENT_STOCK (salvo configuração da empresa).",
        request=AdjustSerializer,
        responses={200: PartDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def adjust(self, request: Request, pk=None) -> Response:
        part = self.get_object()
        data = AdjustSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = data.validated_data
        services.adjust_stock(
            part=part,
            workshop=self.ensure_workshop(values["workshop"]),
            delta=values["delta"],
            reason=values["reason"],
            actor=request.user,
            request=request,
        )
        return self._detail(part)

    @extend_schema(
        tags=[TAG],
        summary="Transferir entre oficinas",
        description=f"{_ADJUST} Dois movimentos ligados (ADR-0012).",
        request=InvTransferSerializer,
        responses={200: PartDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def transfer(self, request: Request, pk=None) -> Response:
        part = self.get_object()
        data = InvTransferSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = data.validated_data
        services.transfer_stock(
            part=part,
            source=self.ensure_workshop(values["source"], "source"),
            target=self.ensure_workshop(values["target"], "target"),
            quantity=values["quantity"],
            reason=values["reason"],
            actor=request.user,
            request=request,
        )
        return self._detail(part)

    @extend_schema(
        tags=[TAG],
        summary="Mínimo e localização numa oficina",
        description=f"{_MANAGE} `min_stock` nulo = usa o mínimo da peça.",
        request=LevelSettingsSerializer,
        responses={200: PartDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def level(self, request: Request, pk=None) -> Response:
        part = self.get_object()
        data = LevelSettingsSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        workshop = self.ensure_workshop(values.pop("workshop"))
        services.set_level_settings(part=part, workshop=workshop, request=request, **values)
        return self._detail(part)


# --- Stock, movimentos e contagens ---------------------------------------------------


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Stock por oficina",
        description=f"{_VIEW} Filtros `workshop`, `low=true` (abaixo do mínimo — RF-INV-06), "
        "`search`.",
        parameters=[OpenApiParameter(n, str, required=False) for n in ("workshop", "low")],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de stock"),
)
class StockLevelViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = LevelSerializer
    permission_map = {"list": "inventory.view", "retrieve": "inventory.view"}

    def scoped_queryset(self, tenant, membership):
        queryset = selectors.with_effective_min(
            selectors.levels_for_membership(tenant=tenant, membership=membership)
        )
        params = self.request.query_params
        if params.get("workshop"):
            queryset = queryset.filter(workshop_id=params["workshop"])
        if params.get("low") == "true":
            queryset = selectors.low_stock(queryset)
        if params.get("search"):
            matching = Part.objects.filter(tenant=tenant).filter(
                selectors.part_search(params["search"])
            )
            queryset = queryset.filter(part__in=matching)
        return queryset.order_by("part__name")


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Histórico de movimentos (RF-INV-07)",
        description=f"{_VIEW} Filtros `part`, `workshop`, `type`, `from`, `to` (ISO 8601).",
        parameters=[
            OpenApiParameter(n, str, required=False)
            for n in ("part", "workshop", "type", "from", "to")
        ],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de movimento"),
)
class StockMovementViewSet(
    _WorkshopScope, mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet
):
    serializer_class = MovementSerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "reverse": "inventory.adjust",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = selectors.movements_for_membership(tenant=tenant, membership=membership)
        queryset = queryset.select_related("reversal")
        params = self.request.query_params
        for param, field in (
            ("part", "part_id"),
            ("workshop", "workshop_id"),
            ("type", "movement_type"),
        ):
            if params.get(param):
                queryset = queryset.filter(**{field: params[param]})
        for param, lookup in (("from", "created_at__gte"), ("to", "created_at__lt")):
            if params.get(param):
                value = parse_datetime(params[param])
                if value is None:
                    raise serializers.ValidationError({param: ["Data inválida (ISO 8601)."]})
                queryset = queryset.filter(**{lookup: value})
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Corrigir movimento (movimento inverso)",
        description=f"{_ADJUST} Os movimentos nunca se apagam (RF-INV-04). "
        "409 MOVEMENT_ALREADY_REVERSED / MOVEMENT_NOT_REVERSIBLE.",
        request=InvReasonSerializer,
        responses={200: MovementSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def reverse(self, request: Request, pk=None) -> Response:
        movement = self.get_object()
        data = InvReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        inverse = services.reverse_movement(
            movement=movement,
            reason=data.validated_data["reason"],
            actor=request.user,
            request=request,
        )
        return Response(MovementSerializer(inverse).data)


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Contagens de inventário", description=_VIEW),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Contagem com linhas",
        responses={200: StockCountDetailSerializer, **_ERRORS},
    ),
)
class StockCountViewSet(
    _WorkshopScope, mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet
):
    serializer_class = StockCountSerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "create": "inventory.adjust",
        "record": "inventory.adjust",
        "close": "inventory.adjust",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = StockCount.objects.filter(
            tenant=tenant,
            workshop_id__in=accessible_workshop_ids(tenant=tenant, membership=membership),
        ).select_related("workshop")
        if self.action != "list":
            queryset = queryset.prefetch_related("lines__part")
        return queryset

    def get_serializer_class(self):
        return StockCountDetailSerializer if self.action == "retrieve" else StockCountSerializer

    def _detail(self, count, code=status.HTTP_200_OK) -> Response:
        fresh = self.get_queryset().prefetch_related("lines__part").get(pk=count.pk)
        return Response(StockCountDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG],
        summary="Abrir contagem (RF-INV-10)",
        description=f"{_ADJUST} Uma contagem aberta por oficina "
        "(409 COUNT_ALREADY_OPEN). Fotografa o stock de todas as peças activas.",
        request=CountOpenSerializer,
        responses={201: StockCountDetailSerializer},
    )
    def create(self, request: Request) -> Response:
        data = CountOpenSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        count = services.open_count(
            workshop=self.ensure_workshop(data.validated_data["workshop"]),
            notes=data.validated_data["notes"],
            actor=request.user,
            request=request,
        )
        return self._detail(count, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Registar quantidades contadas",
        request=CountRecordSerializer,
        responses={200: StockCountDetailSerializer},
    )
    @action(detail=True, methods=["post"])
    def record(self, request: Request, pk=None) -> Response:
        count = self.get_object()
        data = CountRecordSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        services.record_counts(count=count, values=data.validated_data["lines"])
        return self._detail(count)

    @extend_schema(
        tags=[TAG],
        summary="Fechar contagem e gerar ajustes",
        description=f"{_ADJUST} O stock passa a igualar o contado (linhas não "
        "contadas ficam como estão).",
        request=None,
        responses={200: StockCountDetailSerializer},
    )
    @action(detail=True, methods=["post"])
    def close(self, request: Request, pk=None) -> Response:
        count = services.close_count(count=self.get_object(), actor=request.user, request=request)
        return self._detail(count)


# --- Ferramentas (RF-INV-09) --------------------------------------------------------


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar ferramentas",
        description=f"{_VIEW} Filtros `workshop`, `condition`.",
        parameters=[OpenApiParameter(n, str, required=False) for n in ("workshop", "condition")],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de ferramenta"),
)
class ToolViewSet(
    _WorkshopScope, mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet
):
    serializer_class = ToolSerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "create": "inventory.manage",
        "partial_update": "inventory.manage",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = Tool.objects.filter(
            tenant=tenant,
            workshop_id__in=accessible_workshop_ids(tenant=tenant, membership=membership),
        ).select_related("workshop")
        params = self.request.query_params
        if params.get("workshop"):
            queryset = queryset.filter(workshop_id=params["workshop"])
        if params.get("condition"):
            queryset = queryset.filter(condition=params["condition"])
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Registar ferramenta",
        description=f"{_MANAGE} 409 TOOL_CODE_EXISTS.",
        request=ToolWriteSerializer,
        responses={201: ToolSerializer},
    )
    def create(self, request: Request) -> Response:
        data = ToolWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        self.ensure_workshop(values["workshop"])
        tool = services.save_tool(tenant=self.tenant, request=request, **values)
        return Response(ToolSerializer(tool).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar ferramenta (estado, localização)",
        request=ToolWriteSerializer(partial=True),
        responses={200: ToolSerializer},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        tool = self.get_object()
        data = ToolWriteSerializer(data=request.data, partial=True, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        if "workshop" in values:
            self.ensure_workshop(values["workshop"])
        services.save_tool(tenant=self.tenant, tool=tool, request=request, **values)
        return Response(ToolSerializer(tool).data)
