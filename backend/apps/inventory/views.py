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

from apps.accounts.permissions_registry import has_permission
from apps.accounts.viewsets import ScopedViewSet

from . import selectors, services
from .models import Part, PartCategory, StockCount, Tool
from .serializers import (
    AdjustSerializer,
    CountOpenSerializer,
    CountRecordSerializer,
    InvCategoryWriteSerializer,
    InvReasonSerializer,
    MovementSerializer,
    PartCategorySerializer,
    PartSerializer,
    PartWriteSerializer,
    ReceiveSerializer,
    StockCountDetailSerializer,
    StockCountSerializer,
    ToolSerializer,
    ToolWriteSerializer,
)

TAG = "Inventário"
_VIEW = "Permissão: inventory.view (toda a equipa)."
_MANAGE = "Permissão: inventory.manage (Administrador)."
_ADJUST = "Permissão: inventory.adjust (Administrador)."
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED"),
    404: OpenApiResponse(description="NOT_FOUND"),
}


class CostContextMixin:
    """Só quem tem ``inventory.cost`` (Administrador) recebe custos de peças."""

    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = getattr(self.request, "user", None)
        context["show_cost"] = bool(
            user and user.is_authenticated and has_permission(user.role, "inventory.cost")
        )
        return context


# --- Categorias e peças -------------------------------------------------------------


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Listar categorias de peças", description=_VIEW),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de categoria"),
)
class PartCategoryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = PartCategorySerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "create": "inventory.manage",
        "partial_update": "inventory.manage",
    }

    def scoped_queryset(self, user):
        return PartCategory.objects.all()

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
        category = services.save_category(name=data.validated_data["name"])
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
        services.save_category(name=data.validated_data["name"], category=category)
        return Response(PartCategorySerializer(category).data)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar peças com stock",
        description=(
            f"{_VIEW} Filtros `search` (nome, SKU, referência, marca), `category`, `is_active`, "
            "`low_stock=true` (no mínimo ou abaixo dele — RF-INV-06)."
        ),
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in ("category", "is_active", "low_stock")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Detalhe da peça com stock",
        responses={200: PartSerializer, **_ERRORS},
    ),
)
class PartViewSet(
    CostContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet
):
    serializer_class = PartSerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "create": "inventory.manage",
        "partial_update": "inventory.manage",
        "receive": "inventory.adjust",
        "adjust": "inventory.adjust",
    }

    def scoped_queryset(self, user):
        params = self.request.query_params
        queryset = Part.objects.select_related("category")
        if params.get("category"):
            queryset = queryset.filter(category_id=params["category"])
        if params.get("is_active") in ("true", "false"):
            queryset = queryset.filter(is_active=params["is_active"] == "true")
        if params.get("low_stock") == "true":
            queryset = selectors.low_stock_parts(queryset)
        if params.get("search"):
            queryset = queryset.filter(selectors.part_search(params["search"]))
        return queryset

    def _detail(self, part, code=status.HTTP_200_OK) -> Response:
        fresh = Part.objects.select_related("category").get(pk=part.pk)
        serializer = PartSerializer(fresh, context=self.get_serializer_context())
        return Response(serializer.data, status=code)

    @extend_schema(
        tags=[TAG],
        summary="Registar peça",
        description=f"{_MANAGE} SKU único (409 PART_SKU_EXISTS). O stock e o custo "
        "médio resultam dos movimentos de stock.",
        request=PartWriteSerializer,
        responses={201: PartSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = PartWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        part = services.save_part(request=request, **data.validated_data)
        return self._detail(part, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar peça (inclui stock mínimo e localização)",
        description=_MANAGE,
        request=PartWriteSerializer(partial=True),
        responses={200: PartSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        part = self.get_object()
        data = PartWriteSerializer(data=request.data, partial=True, context={"request": request})
        data.is_valid(raise_exception=True)
        services.save_part(part=part, request=request, **data.validated_data)
        return self._detail(part)

    @extend_schema(
        tags=[TAG],
        summary="Entrada de stock (stock inicial ou compra avulsa)",
        description=f"{_ADJUST} Actualiza o custo médio ponderado.",
        request=ReceiveSerializer,
        responses={200: PartSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def receive(self, request: Request, pk=None) -> Response:
        part = self.get_object()
        data = ReceiveSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = data.validated_data
        services.receive_stock(
            part=part,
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
        "INSUFFICIENT_STOCK (salvo configuração da oficina).",
        request=AdjustSerializer,
        responses={200: PartSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def adjust(self, request: Request, pk=None) -> Response:
        part = self.get_object()
        data = AdjustSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = data.validated_data
        services.adjust_stock(
            part=part,
            delta=values["delta"],
            reason=values["reason"],
            actor=request.user,
            request=request,
        )
        return self._detail(part)


# --- Movimentos e contagens ----------------------------------------------------------


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Histórico de movimentos (RF-INV-07)",
        description=f"{_VIEW} Filtros `part`, `type`, `from`, `to` (ISO 8601).",
        parameters=[
            OpenApiParameter(n, str, required=False) for n in ("part", "type", "from", "to")
        ],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de movimento"),
)
class StockMovementViewSet(
    CostContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet
):
    serializer_class = MovementSerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "reverse": "inventory.adjust",
    }

    def scoped_queryset(self, user):
        queryset = selectors.movements().select_related("reversal")
        params = self.request.query_params
        for param, field in (("part", "part_id"), ("type", "movement_type")):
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
        return Response(MovementSerializer(inverse, context=self.get_serializer_context()).data)


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Contagens de inventário", description=_VIEW),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Contagem com linhas",
        responses={200: StockCountDetailSerializer, **_ERRORS},
    ),
)
class StockCountViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = StockCountSerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "create": "inventory.adjust",
        "record": "inventory.adjust",
        "close": "inventory.adjust",
    }

    def scoped_queryset(self, user):
        queryset = StockCount.objects.all()
        # Linhas só no detalhe; nas escritas `_detail()` carrega-as para a resposta.
        if self.action == "retrieve":
            queryset = queryset.prefetch_related("lines__part")
        return queryset

    def get_serializer_class(self):
        return StockCountDetailSerializer if self.action == "retrieve" else StockCountSerializer

    def _detail(self, count, code=status.HTTP_200_OK) -> Response:
        fresh = StockCount.objects.prefetch_related("lines__part").get(pk=count.pk)
        return Response(StockCountDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG],
        summary="Abrir contagem (RF-INV-10)",
        description=f"{_ADJUST} Uma contagem aberta de cada vez "
        "(409 COUNT_ALREADY_OPEN). Fotografa o stock de todas as peças activas.",
        request=CountOpenSerializer,
        responses={201: StockCountDetailSerializer},
    )
    def create(self, request: Request) -> Response:
        data = CountOpenSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        count = services.open_count(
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
        description=f"{_VIEW} Filtro `condition`.",
        parameters=[OpenApiParameter("condition", str, required=False)],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de ferramenta"),
)
class ToolViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = ToolSerializer
    permission_map = {
        "list": "inventory.view",
        "retrieve": "inventory.view",
        "create": "inventory.manage",
        "partial_update": "inventory.manage",
    }

    def scoped_queryset(self, user):
        queryset = Tool.objects.all()
        condition = self.request.query_params.get("condition")
        if condition:
            queryset = queryset.filter(condition=condition)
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
        tool = services.save_tool(request=request, **data.validated_data)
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
        services.save_tool(tool=tool, request=request, **data.validated_data)
        return Response(ToolSerializer(tool).data)
