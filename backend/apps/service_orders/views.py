from django.db.models import Prefetch, Q
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, serializers, status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions_registry import has_permission
from apps.accounts.viewsets import TenantScopedViewSet
from apps.vehicles.services import normalize_plate

from . import selectors, services
from .models import (
    ServiceCatalogItem,
    ServiceCategory,
    ServiceOrderStatusHistory,
    ServiceOrderTask,
)
from .serializers import (
    CatalogItemSerializer,
    CatalogItemWriteSerializer,
    CategoryWriteSerializer,
    OrderCreateSerializer,
    OrderDetailSerializer,
    OrderFromQuoteSerializer,
    OrderSerializer,
    OrderTransitionSerializer,
    OrderUpdateSerializer,
    PartMoveSerializer,
    QuoteCreateSerializer,
    QuoteDecisionSerializer,
    QuoteDetailSerializer,
    QuoteSerializer,
    QuoteUpdateSerializer,
    ReasonSerializer,
    ServiceCategorySerializer,
    TaskSerializer,
    TaskUpdateSerializer,
    TaskWriteSerializer,
)

TAG_CATALOG = "Catálogo de serviços"
TAG_QUOTES = "Orçamentos"
TAG_ORDERS = "Ordens de serviço"
TAG_TASKS = "Tarefas"
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED | TENANT_REQUIRED"),
    404: OpenApiResponse(description="NOT_FOUND (inclui outras empresas e oficinas sem acesso)"),
}


def _search(queryset, term: str):
    """Pesquisa por número, matrícula ou cliente."""
    term = (term or "").strip()
    if not term:
        return queryset
    query = Q(number__icontains=term) | Q(customer__name__icontains=term)
    plate = normalize_plate(term)
    if plate:
        query |= Q(vehicle__plate_normalized__contains=plate)
    return queryset.filter(query)


# --- Catálogo ----------------------------------------------------------------------


@extend_schema_view(
    list=extend_schema(tags=[TAG_CATALOG], summary="Listar categorias"),
    retrieve=extend_schema(tags=[TAG_CATALOG], summary="Detalhe de categoria"),
)
class ServiceCategoryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = ServiceCategorySerializer
    permission_map = {
        "list": "catalog.view",
        "retrieve": "catalog.view",
        "create": "catalog.manage",
        "partial_update": "catalog.manage",
    }

    def scoped_queryset(self, tenant, membership):
        return ServiceCategory.objects.filter(tenant=tenant)

    @extend_schema(
        tags=[TAG_CATALOG],
        summary="Criar categoria",
        description="Permissão: catalog.manage (gestão). 409 CATEGORY_EXISTS.",
        request=CategoryWriteSerializer,
        responses={201: ServiceCategorySerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = CategoryWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        category = services.save_category(tenant=self.tenant, name=data.validated_data["name"])
        return Response(ServiceCategorySerializer(category).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG_CATALOG],
        summary="Renomear categoria",
        request=CategoryWriteSerializer,
        responses={200: ServiceCategorySerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        category = self.get_object()
        data = CategoryWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        category = services.save_category(
            tenant=self.tenant, name=data.validated_data["name"], category=category
        )
        return Response(ServiceCategorySerializer(category).data)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_CATALOG],
        summary="Listar serviços do catálogo",
        description="Permissão: catalog.view (toda a equipa). Filtros `search`, `category`, "
        "`is_active`.",
        parameters=[
            OpenApiParameter("category", str, required=False),
            OpenApiParameter("is_active", bool, required=False),
        ],
    ),
    retrieve=extend_schema(tags=[TAG_CATALOG], summary="Detalhe de serviço"),
)
class CatalogItemViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = CatalogItemSerializer
    permission_map = {
        "list": "catalog.view",
        "retrieve": "catalog.view",
        "create": "catalog.manage",
        "partial_update": "catalog.manage",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = ServiceCatalogItem.objects.filter(tenant=tenant).select_related("category")
        params = self.request.query_params
        if params.get("category"):
            queryset = queryset.filter(category_id=params["category"])
        if params.get("is_active") in ("true", "false"):
            queryset = queryset.filter(is_active=params["is_active"] == "true")
        term = (params.get("search") or "").strip()
        if term:
            queryset = queryset.filter(Q(name__icontains=term) | Q(code__iexact=term))
        return queryset

    @extend_schema(
        tags=[TAG_CATALOG],
        summary="Criar serviço",
        description="Permissão: catalog.manage (gestão). 409 CATALOG_CODE_EXISTS.",
        request=CatalogItemWriteSerializer,
        responses={201: CatalogItemSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = CatalogItemWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        item = services.save_catalog_item(
            tenant=self.tenant, request=request, **data.validated_data
        )
        return Response(CatalogItemSerializer(item).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG_CATALOG],
        summary="Editar / desactivar serviço",
        description="Alterar o preço não muda orçamentos nem OS existentes (snapshot).",
        request=CatalogItemWriteSerializer(partial=True),
        responses={200: CatalogItemSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        item = self.get_object()
        data = CatalogItemWriteSerializer(
            data=request.data, partial=True, context={"request": request}
        )
        data.is_valid(raise_exception=True)
        item = services.save_catalog_item(
            tenant=self.tenant, item=item, request=request, **data.validated_data
        )
        return Response(CatalogItemSerializer(item).data)


# --- Orçamentos --------------------------------------------------------------------


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_QUOTES],
        summary="Listar orçamentos",
        description="Permissão: quotes.view. Só oficinas acessíveis; o Mecânico só os das suas "
        "OS/diagnósticos. Filtros `status`, `service_order`, `diagnostic`, `search` (número, "
        "matrícula, cliente).",
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in ("status", "service_order", "diagnostic")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG_QUOTES],
        summary="Detalhe de orçamento (linhas e decisão)",
        responses={200: QuoteDetailSerializer, **_ERRORS},
    ),
)
class QuoteViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = QuoteSerializer
    permission_map = {
        "list": "quotes.view",
        "retrieve": "quotes.view",
        "create": "quotes.manage",
        "partial_update": "quotes.manage",
        "send": "quotes.manage",
        "decide": "quotes.decide",
        "create_order": "service_orders.manage",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = selectors.quotes_for_membership(tenant=tenant, membership=membership)
        if self.action != "list":
            queryset = queryset.prefetch_related("items__part")
        params = self.request.query_params
        for param, field in (
            ("status", "status"),
            ("service_order", "service_order_id"),
            ("diagnostic", "diagnostic_id"),
        ):
            if params.get(param):
                queryset = queryset.filter(**{field: params[param]})
        return _search(queryset, params.get("search"))

    def get_serializer_class(self):
        return QuoteDetailSerializer if self.action == "retrieve" else QuoteSerializer

    def _detail(self, quote, code=status.HTTP_200_OK) -> Response:
        fresh = self.get_queryset().get(pk=quote.pk)
        return Response(QuoteDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Criar orçamento",
        description=(
            "Permissão: quotes.manage. Com `service_order` (inicial ou trabalho adicional) ou "
            "`diagnostic` (RF-DIA-07), oficina/cliente/veículo vêm deles. Totais calculados no "
            "servidor (ADR-0008); preço e descrição vêm do catálogo quando omitidos, a taxa da "
            "empresa (409 VAT_RATE_NOT_CONFIGURED). 409 QUOTE_PENDING_FOR_ORDER."
        ),
        request=QuoteCreateSerializer,
        responses={201: QuoteDetailSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = QuoteCreateSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        quote = services.create_quote(
            membership=self.membership, actor=request.user, request=request, **data.validated_data
        )
        return self._detail(quote, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Editar orçamento",
        description=(
            "Permissão: quotes.manage. `items` substitui todas as linhas. Editar um orçamento "
            "enviado cria nova revisão e volta a rascunho. Aprovado/rejeitado: 409 QUOTE_LOCKED."
        ),
        request=QuoteUpdateSerializer,
        responses={200: QuoteDetailSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        quote = self.get_object()
        data = QuoteUpdateSerializer(data=request.data, partial=True, context={"request": request})
        data.is_valid(raise_exception=True)
        services.update_quote(quote=quote, request=request, **data.validated_data)
        return self._detail(quote)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Enviar ao cliente",
        description="Permissão: quotes.manage. A OS associada passa a Aguardando aprovação.",
        request=None,
        responses={200: QuoteDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def send(self, request: Request, pk=None) -> Response:
        quote = services.send_quote(quote=self.get_object(), actor=request.user, request=request)
        return self._detail(quote)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Registar aprovação ou rejeição do cliente",
        description=(
            "Permissão: quotes.decide (atendimento). Regista canal e nome de quem decidiu "
            "(RF-SOR-04). Aprovar copia as linhas para a OS (snapshot) e aprova-a. Rejeitar exige "
            "`reason`. Fora da validade: 409 QUOTE_EXPIRED."
        ),
        request=QuoteDecisionSerializer,
        responses={200: QuoteDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def decide(self, request: Request, pk=None) -> Response:
        quote = self.get_object()
        data = QuoteDecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.decide_quote(
            quote=quote, actor=request.user, request=request, **data.validated_data
        )
        return self._detail(quote)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Abrir OS a partir de orçamento aprovado",
        description=(
            "Permissão: service_orders.manage. A OS nasce aprovada, com as linhas do orçamento. "
            "Sem diagnóstico, exige `mileage_in`."
        ),
        request=OrderFromQuoteSerializer,
        responses={201: OrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="create-order")
    def create_order(self, request: Request, pk=None) -> Response:
        quote = self.get_object()
        data = OrderFromQuoteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        order = services.create_order_from_quote(
            quote=quote,
            membership=self.membership,
            actor=request.user,
            request=request,
            **data.validated_data,
        )
        order = _order_detail_queryset(
            selectors.orders_for_membership(tenant=self.tenant, membership=self.membership)
        ).get(pk=order.pk)
        return Response(OrderDetailSerializer(order).data, status=status.HTTP_201_CREATED)


# --- Ordens de serviço -------------------------------------------------------------


def _order_detail_queryset(queryset):
    return queryset.prefetch_related(
        "items__part",
        Prefetch("tasks", queryset=ServiceOrderTask.objects.select_related("mechanic")),
        Prefetch(
            "history", queryset=ServiceOrderStatusHistory.objects.select_related("changed_by")
        ),
        "quotes__workshop",
        "quotes__customer",
        "quotes__vehicle",
    )


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_ORDERS],
        summary="Listar OS",
        description=(
            "Permissão: service_orders.view. Só oficinas acessíveis; o Mecânico só as OS onde tem "
            "tarefas ou é responsável. Filtros `status` (lista com vírgulas), `vehicle`, "
            "`customer`, `workshop`, `search` (número, matrícula, cliente)."
        ),
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in ("status", "vehicle", "customer", "workshop")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG_ORDERS],
        summary="Detalhe da OS (linhas, tarefas, histórico, orçamentos)",
        responses={200: OrderDetailSerializer, **_ERRORS},
    ),
)
class ServiceOrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = OrderSerializer
    permission_map = {
        "list": "service_orders.view",
        "retrieve": "service_orders.view",
        "create": "service_orders.manage",
        "partial_update": "service_orders.manage",
        # A permissão concreta depende do estado de destino (verificada no handler).
        "transition": "service_orders.view",
        "reopen": "service_orders.reopen",
        "issue_parts": "inventory.issue",
        "return_parts": "inventory.issue",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = selectors.orders_for_membership(tenant=tenant, membership=membership)
        if self.action != "list":
            queryset = _order_detail_queryset(queryset)
        params = self.request.query_params
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        for param, field in (
            ("vehicle", "vehicle_id"),
            ("customer", "customer_id"),
            ("workshop", "workshop_id"),
        ):
            if params.get(param):
                queryset = queryset.filter(**{field: params[param]})
        return _search(queryset, params.get("search"))

    def get_serializer_class(self):
        return OrderDetailSerializer if self.action == "retrieve" else OrderSerializer

    def _detail(self, order, code=status.HTTP_200_OK) -> Response:
        fresh = self.get_queryset().get(pk=order.pk)
        return Response(OrderDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Abrir OS",
        description=(
            "Permissão: service_orders.manage. Número `<OFICINA>-<ANO>-<NNNNNN>` (ADR-0009). Com "
            "`diagnostic`, os dados e a quilometragem vêm dele (orçamentos já aprovados do "
            "diagnóstico entram na OS). Sem diagnóstico, `mileage_in` é obrigatório e fica no "
            "histórico do veículo. Limite mensal do plano: 403 PLAN_LIMIT_REACHED."
        ),
        request=OrderCreateSerializer,
        responses={201: OrderDetailSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = OrderCreateSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        order = services.create_order(
            membership=self.membership, actor=request.user, request=request, **data.validated_data
        )
        return self._detail(order, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Editar OS (prioridade, prazo, responsável, notas)",
        description="Permissão: service_orders.manage. OS fechadas: 409 ORDER_CLOSED.",
        request=OrderUpdateSerializer,
        responses={200: OrderDetailSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = OrderUpdateSerializer(data=request.data, partial=True, context={"request": request})
        data.is_valid(raise_exception=True)
        services.update_order(order=order, request=request, **data.validated_data)
        return self._detail(order)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Mudar estado da OS",
        description=(
            "Transições manuais de 02 §5.1 (Aprovada e Aguardando aprovação resultam dos "
            "orçamentos). Permissões por destino: Em diagnóstico — service_orders.manage; Em "
            "execução/Aguardando peças/Controlo de qualidade/Concluída — service_orders.execute; "
            "Entregue — service_orders.deliver; Cancelada — service_orders.cancel (motivo). "
            "Em execução exige tarefas (409 ORDER_NO_TASKS); controlo de qualidade e conclusão "
            "exigem tarefas concluídas (409 ORDER_TASKS_PENDING); concluir exige `mileage_out`."
        ),
        request=OrderTransitionSerializer,
        responses={200: OrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def transition(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = OrderTransitionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        to = data.validated_data["to"]
        code = services.TRANSITION_PERMISSION.get(to)
        if code and not has_permission(self.membership.role, code):
            raise PermissionDenied("Não tem permissão para esta mudança de estado.")
        services.transition_order(
            order=order,
            to=to,
            reason=data.validated_data["reason"],
            mileage_out=data.validated_data.get("mileage_out"),
            actor=request.user,
            request=request,
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Reabrir OS concluída ou entregue",
        description="Permissão: service_orders.reopen (gestão). Motivo obrigatório; auditado.",
        request=ReasonSerializer,
        responses={200: OrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def reopen(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.reopen_order(
            order=order, reason=data.validated_data["reason"], actor=request.user, request=request
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Aplicar peças (saída de stock, RF-SOR-10)",
        description=(
            "Permissão: inventory.issue (gestão, Chefe de oficina, Mecânico). Retira do stock da "
            "oficina da OS as peças das linhas indicadas (linhas ligadas a uma peça). OS aprovada "
            "ou em execução (409 ORDER_NOT_IN_PROGRESS); nunca mais do que a quantidade aprovada "
            "(409 PART_QUANTITY_EXCEEDED); stock insuficiente: 409 INSUFFICIENT_STOCK."
        ),
        request=PartMoveSerializer,
        responses={200: OrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="issue-parts")
    def issue_parts(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = PartMoveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.issue_parts(
            order=order, lines=data.validated_data["lines"], actor=request.user, request=request
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Devolver peças ao stock",
        description=(
            "Permissão: inventory.issue. Devolve peças aplicadas e não usadas, ao custo a que "
            "saíram. Uma OS com peças aplicadas não pode ser cancelada "
            "(409 ORDER_HAS_ISSUED_PARTS)."
        ),
        request=PartMoveSerializer,
        responses={200: OrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="return-parts")
    def return_parts(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = PartMoveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.return_parts(
            order=order,
            lines=data.validated_data["lines"],
            reason=data.validated_data["reason"],
            actor=request.user,
            request=request,
        )
        return self._detail(order)


# --- Tarefas -----------------------------------------------------------------------


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_TASKS],
        summary="Listar tarefas",
        description=(
            'Permissão: service_orders.view. O Mecânico vê só as suas (ecrã "As minhas '
            'tarefas"). Filtros `service_order`, `mechanic`, `status` (lista com vírgulas).'
        ),
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in ("service_order", "mechanic", "status")
        ],
    ),
    retrieve=extend_schema(tags=[TAG_TASKS], summary="Detalhe de tarefa"),
)
class TaskViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = TaskSerializer
    permission_map = {
        "list": "service_orders.view",
        "retrieve": "service_orders.view",
        "create": "tasks.manage",
        "partial_update": "tasks.manage",
        "destroy": "tasks.manage",
        "start": "tasks.work",
        "pause": "tasks.work",
        "complete": "tasks.work",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = selectors.tasks_for_membership(tenant=tenant, membership=membership)
        params = self.request.query_params
        if params.get("service_order"):
            queryset = queryset.filter(service_order_id=params["service_order"])
        if params.get("mechanic"):
            queryset = queryset.filter(mechanic_id=params["mechanic"])
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        return queryset

    @extend_schema(
        tags=[TAG_TASKS],
        summary="Atribuir tarefa",
        description=(
            "Permissão: tasks.manage (gestão e Chefe de oficina). OS aprovada ou em execução "
            "(409 ORDER_NOT_APPROVED); mecânico activo da mesma oficina."
        ),
        request=TaskWriteSerializer,
        responses={201: TaskSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = TaskWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        order = values.pop("service_order")
        visible = selectors.orders_for_membership(tenant=self.tenant, membership=self.membership)
        if not visible.filter(pk=order.pk).exists():
            raise serializers.ValidationError({"service_order": ["Registo não encontrado."]})
        task = services.create_task(order=order, request=request, **values)
        return Response(TaskSerializer(task).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG_TASKS],
        summary="Editar / reatribuir tarefa",
        description="Permissão: tasks.manage. Reatribuir só pendentes; concluídas: "
        "409 TASK_LOCKED.",
        request=TaskUpdateSerializer,
        responses={200: TaskSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        task = self.get_object()
        data = TaskUpdateSerializer(data=request.data, partial=True, context={"request": request})
        data.is_valid(raise_exception=True)
        task = services.update_task(task=task, request=request, **data.validated_data)
        return Response(TaskSerializer(task).data)

    @extend_schema(
        tags=[TAG_TASKS],
        summary="Remover tarefa",
        description="Permissão: tasks.manage. Só pendentes sem tempo registado.",
        responses={204: None, **_ERRORS},
    )
    def destroy(self, request: Request, pk=None) -> Response:
        services.delete_task(task=self.get_object(), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _work(self, request: Request, action_name: str) -> Response:
        task = services.work_on_task(
            task=self.get_object(), action=action_name, membership=self.membership, request=request
        )
        return Response(TaskSerializer(task).data)

    @extend_schema(
        tags=[TAG_TASKS],
        summary="Iniciar / retomar tarefa",
        description=(
            "Permissão: tasks.work; o Mecânico só nas suas. A OS tem de estar em execução "
            "(409 ORDER_NOT_IN_PROGRESS); uma tarefa em curso por mecânico "
            "(409 TASK_ALREADY_RUNNING)."
        ),
        request=None,
        responses={200: TaskSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def start(self, request: Request, pk=None) -> Response:
        return self._work(request, "start")

    @extend_schema(
        tags=[TAG_TASKS],
        summary="Pausar tarefa",
        request=None,
        responses={200: TaskSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def pause(self, request: Request, pk=None) -> Response:
        return self._work(request, "pause")

    @extend_schema(
        tags=[TAG_TASKS],
        summary="Concluir tarefa",
        request=None,
        responses={200: TaskSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def complete(self, request: Request, pk=None) -> Response:
        return self._work(request, "complete")
