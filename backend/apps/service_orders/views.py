from django.db.models import Exists, F, OuterRef, Prefetch, Q, Subquery
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, serializers, status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.permissions_registry import has_permission
from apps.accounts.viewsets import ScopedViewSet
from apps.billing.models import Invoice, InvoiceStatus
from apps.files.services import file_response
from apps.vehicles.services import normalize_plate

from . import selectors, services
from .models import (
    QualityCheck,
    ReceptionPhoto,
    ServiceCatalogItem,
    ServiceCategory,
    ServiceOrderStatusHistory,
    ServiceOrderTask,
)
from .serializers import (
    CatalogItemSerializer,
    CatalogItemWriteSerializer,
    CategoryWriteSerializer,
    DiscountDecisionSerializer,
    DiscountRequestSerializer,
    OptionalReasonSerializer,
    OrderCreateSerializer,
    OrderDetailSerializer,
    OrderFromQuoteSerializer,
    OrderSerializer,
    OrderTransitionSerializer,
    OrderUpdateSerializer,
    PartMoveSerializer,
    PartRequestDecisionSerializer,
    PartRequestSerializer,
    PartRequestWriteSerializer,
    ProofUploadSerializer,
    QualityCheckWriteSerializer,
    QuoteCreateSerializer,
    QuoteDecisionSerializer,
    QuoteDetailSerializer,
    QuoteSerializer,
    QuoteUpdateSerializer,
    ReasonSerializer,
    ReceptionPhotoSerializer,
    ReceptionPhotoUploadSerializer,
    ServiceCategorySerializer,
    TaskSerializer,
    TaskUpdateSerializer,
    TaskWriteSerializer,
)

TAG_CATALOG = "Catálogo de serviços"
TAG_QUOTES = "Orçamentos"
TAG_ORDERS = "Ordens de serviço"
TAG_TASKS = "Tarefas"
TAG_PART_REQUESTS = "Pedidos de peças"
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED"),
    404: OpenApiResponse(description="NOT_FOUND (inclui registos fora do âmbito do perfil)"),
}


def _not_found(field: str) -> serializers.ValidationError:
    # Mesma mensagem que um id inexistente: não revela registos fora do âmbito.
    return serializers.ValidationError({field: ["Registo não encontrado."]})


def _ensure_quote_scope(user, values: dict) -> None:
    """O orçamento só pode ser criado sobre OS/diagnósticos que o utilizador vê.

    Sem isto, um Mecânico (com `quotes.manage`) criaria orçamentos sobre o trabalho
    de outros indicando um id qualquer.
    """
    from apps.diagnostics.selectors import diagnostics_for_user

    order = values.get("service_order")
    if order is not None and not selectors.orders_for_user(user).filter(pk=order.pk).exists():
        raise _not_found("service_order")
    diagnostic = values.get("diagnostic")
    if diagnostic is not None and not diagnostics_for_user(user).filter(pk=diagnostic.pk).exists():
        raise _not_found("diagnostic")
    if user.role == Role.MECHANIC and order is None and diagnostic is None:
        raise PermissionDenied("O Mecânico só orça trabalho seu: indique a OS ou o diagnóstico.")


def _restrict_mechanic_pricing(user, items) -> None:
    """O Mecânico propõe trabalho, a Recepção/Administração decide o preço: não aplica
    descontos nem altera preços de tabela (catálogo/peças). Em linhas livres, sem
    tabela, indica o preço."""
    if user.role != Role.MECHANIC or not items:
        return
    for position, item in enumerate(items, start=1):
        has_source = item.get("service_item") is not None or item.get("part") is not None
        if item.get("discount") or (has_source and item.get("unit_price") is not None):
            raise PermissionDenied(
                f"Linha {position}: o Mecânico não altera preços de tabela nem aplica descontos."
            )


def _with_billing(queryset):
    """Estado da cobrança (documento em vigor) na própria consulta da lista."""
    active = Invoice.objects.filter(service_order=OuterRef("pk")).exclude(
        status=InvoiceStatus.ANULADA
    )
    return queryset.annotate(
        invoice_status=Subquery(active.values("status")[:1]),
        invoice_balance=Subquery(
            active.annotate(balance=F("total") - F("paid_amount")).values("balance")[:1]
        ),
        invoice_credit=Exists(active.filter(credit_authorized_at__isnull=False)),
    )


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
class ServiceCategoryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = ServiceCategorySerializer
    permission_map = {
        "list": "catalog.view",
        "retrieve": "catalog.view",
        "create": "catalog.manage",
        "partial_update": "catalog.manage",
    }

    def scoped_queryset(self, user):
        return ServiceCategory.objects.all()

    @extend_schema(
        tags=[TAG_CATALOG],
        summary="Criar categoria",
        description="Permissão: catalog.manage (Administrador). 409 CATEGORY_EXISTS.",
        request=CategoryWriteSerializer,
        responses={201: ServiceCategorySerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = CategoryWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        category = services.save_category(name=data.validated_data["name"])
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
        category = services.save_category(name=data.validated_data["name"], category=category)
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
class CatalogItemViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = CatalogItemSerializer
    permission_map = {
        "list": "catalog.view",
        "retrieve": "catalog.view",
        "create": "catalog.manage",
        "partial_update": "catalog.manage",
    }

    def scoped_queryset(self, user):
        queryset = ServiceCatalogItem.objects.select_related("category")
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
        description="Permissão: catalog.manage (Administrador). 409 CATALOG_CODE_EXISTS.",
        request=CatalogItemWriteSerializer,
        responses={201: CatalogItemSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = CatalogItemWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        item = services.save_catalog_item(request=request, **data.validated_data)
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
        item = services.save_catalog_item(item=item, request=request, **data.validated_data)
        return Response(CatalogItemSerializer(item).data)


# --- Orçamentos --------------------------------------------------------------------


def _quote_detail_queryset(queryset):
    return queryset.prefetch_related("items__part").select_related(
        "decision_proof", "discount_requested_by", "discount_decided_by"
    )


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_QUOTES],
        summary="Listar orçamentos",
        description="Permissão: quotes.view. O Mecânico só vê os das suas OS/diagnósticos. "
        "Filtros `status` (lista com vírgulas), `service_order`, `diagnostic`, "
        "`discount_approval` (ex.: PENDENTE), "
        "`search` (número, matrícula, cliente).",
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in ("status", "service_order", "diagnostic", "discount_approval")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG_QUOTES],
        summary="Detalhe de orçamento (linhas e decisão)",
        responses={200: QuoteDetailSerializer, **_ERRORS},
    ),
)
class QuoteViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = QuoteSerializer
    permission_map = {
        "list": "quotes.view",
        "retrieve": "quotes.view",
        "create": "quotes.manage",
        "partial_update": "quotes.manage",
        "send": "quotes.manage",
        "decide": "quotes.decide",
        "request_discount": "quotes.manage",
        "decide_discount": "quotes.approve_discount",
        "decision_proof": "quotes.view",
        "upload_decision_proof": "quotes.decide",
        "create_order": "service_orders.manage",
    }

    def scoped_queryset(self, user):
        queryset = selectors.quotes_for_user(user)
        # Linhas só para a leitura do detalhe: nas escritas, `initial()` resolve o
        # objecto (âmbito/404) sem elas e `_detail()` prefetcha-as para a resposta.
        if self.action == "retrieve":
            queryset = _quote_detail_queryset(queryset)
        params = self.request.query_params
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        for param, field in (
            ("service_order", "service_order_id"),
            ("diagnostic", "diagnostic_id"),
            ("discount_approval", "discount_approval"),
        ):
            if params.get(param):
                queryset = queryset.filter(**{field: params[param]})
        return _search(queryset, params.get("search"))

    def get_serializer_class(self):
        return QuoteDetailSerializer if self.action == "retrieve" else QuoteSerializer

    def _detail(self, quote, code=status.HTTP_200_OK) -> Response:
        fresh = _quote_detail_queryset(self.get_queryset()).get(pk=quote.pk)
        return Response(QuoteDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Criar orçamento",
        description=(
            "Permissão: quotes.manage. Com `service_order` (inicial ou trabalho adicional) ou "
            "`diagnostic`, cliente/veículo vêm deles. Totais calculados no "
            "servidor; preço e descrição vêm do catálogo quando omitidos, a taxa da "
            "oficina (409 VAT_RATE_NOT_CONFIGURED). Número `ORC-<ANO>-<NNNNNN>`. "
            "409 QUOTE_PENDING_FOR_ORDER."
        ),
        request=QuoteCreateSerializer,
        responses={201: QuoteDetailSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = QuoteCreateSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = data.validated_data
        _ensure_quote_scope(request.user, values)
        _restrict_mechanic_pricing(request.user, values.get("items"))
        quote = services.create_quote(actor=request.user, request=request, **values)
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
        _restrict_mechanic_pricing(request.user, data.validated_data.get("items"))
        services.update_quote(quote=quote, request=request, **data.validated_data)
        return self._detail(quote)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Enviar ao cliente",
        description=(
            "Permissão: quotes.manage. A OS associada passa a Aguardando aprovação. Um desconto "
            "acima do limite de quem envia exige aprovação do gerente "
            "(409 DISCOUNT_APPROVAL_REQUIRED, `details.percent` e `details.limit`)."
        ),
        request=None,
        responses={200: QuoteDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def send(self, request: Request, pk=None) -> Response:
        quote = services.send_quote(quote=self.get_object(), actor=request.user, request=request)
        return self._detail(quote)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Confirmar ou rejeitar o orçamento",
        description=(
            "Permissão: quotes.decide. Quem decide é a oficina, em rascunho ou enviado; `channel` "
            "e `decided_by_name` são opcionais (por omissão, o utilizador). "
            "Aprovar copia as linhas para a OS (snapshot) e aprova-a. "
            "Rejeitar exige `reason`. Fora da validade: 409 QUOTE_EXPIRED."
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
        tags=[TAG_QUOTES],
        summary="Pedir aprovação do desconto",
        description=(
            "Permissão: quotes.manage. Para orçamentos em rascunho com desconto. "
            "409 NO_DISCOUNT, DISCOUNT_ALREADY_REQUESTED, QUOTE_LOCKED."
        ),
        request=DiscountRequestSerializer,
        responses={200: QuoteDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="request-discount")
    def request_discount(self, request: Request, pk=None) -> Response:
        quote = self.get_object()
        data = DiscountRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.request_discount_approval(
            quote=quote, actor=request.user, request=request, **data.validated_data
        )
        return self._detail(quote)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Aprovar ou recusar o desconto",
        description=(
            "Permissão: quotes.approve_discount (Direcção). Quem pediu não decide "
            "(403 SELF_APPROVAL_NOT_ALLOWED). Recusar exige `note`. Aprovar fixa a "
            "percentagem: um desconto maior volta a exigir aprovação. 409 NO_DISCOUNT_REQUEST."
        ),
        request=DiscountDecisionSerializer,
        responses={200: QuoteDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="decide-discount")
    def decide_discount(self, request: Request, pk=None) -> Response:
        quote = self.get_object()
        data = DiscountDecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.decide_discount(
            quote=quote, actor=request.user, request=request, **data.validated_data
        )
        return self._detail(quote)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Comprovativo da decisão do cliente (conteúdo)",
        description="Permissão: quotes.view. 404 se ainda não foi guardado.",
        responses={(200, "*/*"): OpenApiTypes.BINARY, **_ERRORS},
    )
    @action(
        detail=True,
        methods=["get"],
        url_path="decision-proof",
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def decision_proof(self, request: Request, pk=None):
        quote = self.get_object()
        if not quote.decision_proof_id:
            raise NotFound("O orçamento não tem comprovativo.")
        return file_response(quote.decision_proof)

    @extend_schema(
        tags=[TAG_QUOTES],
        summary="Guardar o comprovativo da decisão (multipart)",
        description=(
            "Permissão: quotes.decide. Campo `file` (fotografia ou PDF). Só depois de "
            "registada a decisão (409 QUOTE_NOT_DECIDED); não se substitui "
            "(409 PROOF_ALREADY_STORED)."
        ),
        request={"multipart/form-data": ProofUploadSerializer},
        responses={200: QuoteDetailSerializer, **_ERRORS},
    )
    @decision_proof.mapping.post
    def upload_decision_proof(self, request: Request, pk=None) -> Response:
        quote = self.get_object()
        data = ProofUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.attach_decision_proof(
            quote=quote, upload=data.validated_data["file"], actor=request.user, request=request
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
            actor=request.user,
            request=request,
            **data.validated_data,
        )
        order = _order_detail_queryset(selectors.orders_for_user(request.user)).get(pk=order.pk)
        return Response(OrderDetailSerializer(order).data, status=status.HTTP_201_CREATED)


# --- Ordens de serviço -------------------------------------------------------------


def _order_detail_queryset(queryset):
    return queryset.prefetch_related(
        "items__part",
        Prefetch("tasks", queryset=ServiceOrderTask.objects.select_related("mechanic")),
        Prefetch(
            "history", queryset=ServiceOrderStatusHistory.objects.select_related("changed_by")
        ),
        "quotes__customer",
        "quotes__vehicle",
        Prefetch("reception_photos", queryset=ReceptionPhoto.objects.select_related("file")),
        Prefetch("quality_checks", queryset=QualityCheck.objects.select_related("inspector")),
    ).select_related("reception_validated_by", "exceptional_start_by")


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_ORDERS],
        summary="Listar OS",
        description=(
            "Permissão: service_orders.view. O Mecânico só vê as OS onde tem tarefas ou é "
            "responsável. Filtros `status` (lista com vírgulas), `vehicle`, `customer`, "
            "`invoiced` (true/false: com documento de cobrança em vigor), "
            "`search` (número, matrícula, cliente). `billing`: estado da cobrança."
        ),
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in ("status", "vehicle", "customer", "invoiced")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG_ORDERS],
        summary="Detalhe da OS (linhas, tarefas, histórico, orçamentos)",
        responses={200: OrderDetailSerializer, **_ERRORS},
    ),
)
class ServiceOrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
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
        "validate_reception": "service_orders.manage",
        "reception_photos": "service_orders.view",
        "upload_reception_photo": "service_orders.manage",
        "exceptional_start": "service_orders.authorize_exception",
        "quality_check": "service_orders.quality",
        "quality_checklist": "service_orders.view",
    }

    def scoped_queryset(self, user):
        queryset = selectors.orders_for_user(user)
        # Linhas/tarefas/histórico só para a leitura do detalhe. Nas escritas,
        # `initial()` resolve o objecto com o mesmo âmbito (404 fora dele) mas sem
        # prefetch, e `_detail()` carrega-os uma vez para a resposta.
        if self.action == "retrieve":
            queryset = _order_detail_queryset(queryset)
        params = self.request.query_params
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        for param, field in (("vehicle", "vehicle_id"), ("customer", "customer_id")):
            if params.get(param):
                queryset = queryset.filter(**{field: params[param]})
        if self.action == "list":
            queryset = _with_billing(queryset)
            if params.get("invoiced") in ("true", "false"):
                queryset = queryset.filter(invoice_status__isnull=params["invoiced"] == "false")
        return _search(queryset, params.get("search"))

    def get_serializer_class(self):
        return OrderDetailSerializer if self.action == "retrieve" else OrderSerializer

    def _detail(self, order, code=status.HTTP_200_OK) -> Response:
        fresh = _order_detail_queryset(self.get_queryset()).get(pk=order.pk)
        return Response(OrderDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Abrir OS",
        description=(
            "Permissão: service_orders.manage. Número `OS-<ANO>-<NNNNNN>`. Com "
            "`diagnostic`, os dados e a quilometragem vêm dele (orçamentos já aprovados do "
            "diagnóstico entram na OS). Sem diagnóstico, `mileage_in` é obrigatório e fica no "
            "histórico do veículo."
        ),
        request=OrderCreateSerializer,
        responses={201: OrderDetailSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = OrderCreateSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        order = services.create_order(actor=request.user, request=request, **data.validated_data)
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
            "Transições manuais (Aprovada e Aguardando aprovação resultam dos "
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
        if code and not has_permission(request.user.role, code):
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
        description=(
            "Permissão: service_orders.reopen (Administrador). Motivo obrigatório; auditado."
        ),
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
        summary="Aplicar peças (saída de stock)",
        description=(
            "Permissão: inventory.issue (todos os perfis). Retira do stock as peças das linhas "
            "indicadas (linhas ligadas a uma peça). OS aprovada "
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

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Validar a recepção do veículo",
        description=(
            "Permissão: service_orders.manage. Exige a reclamação do cliente. Depois de "
            "validada, os dados e as fotografias da recepção já não se alteram "
            "(409 RECEPTION_VALIDATED)."
        ),
        request=None,
        responses={200: OrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="validate-reception")
    def validate_reception(self, request: Request, pk=None) -> Response:
        order = services.validate_reception(
            order=self.get_object(), actor=request.user, request=request
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Início excepcional (sem orçamento aprovado)",
        description=(
            "Permissão: service_orders.authorize_exception (Direcção). Exige `reason`; só de "
            "Aberta, Em diagnóstico ou Aguardando aprovação. A OS passa a Aprovada (o Chefe "
            "distribui as tarefas e inicia) e o motivo fica no histórico e na auditoria."
        ),
        request=ReasonSerializer,
        responses={200: OrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="exceptional-start")
    def exceptional_start(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        order = services.exceptional_start(
            order=order, reason=data.validated_data["reason"], actor=request.user, request=request
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Pontos da checklist de controlo de qualidade",
        description="Permissão: service_orders.view.",
        responses={200: serializers.ListSerializer(child=serializers.CharField())},
    )
    @action(detail=False, methods=["get"], url_path="quality-checklist")
    def quality_checklist(self, request: Request) -> Response:
        return Response(list(services.QUALITY_CHECKLIST))

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Registar o controlo de qualidade",
        description=(
            "Permissão: service_orders.quality (Chefe, Direcção). OS em controlo de qualidade. "
            "`items`: todos os pontos da checklist (`label`, `ok`, `note`). Aprovar exige todos "
            "conformes e `mileage_out` (OS concluída); reprovar devolve à execução (motivo: "
            "pontos não conformes e `notes`). Quem trabalhou na OS não inspecciona "
            "(403 SELF_INSPECTION_NOT_ALLOWED)."
        ),
        request=QualityCheckWriteSerializer,
        responses={200: OrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="quality-check")
    def quality_check(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = QualityCheckWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        order = services.quality_check(
            order=order, actor=request.user, request=request, **data.validated_data
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Fotografias da recepção",
        description="Permissão: service_orders.view.",
        responses={200: ReceptionPhotoSerializer(many=True), **_ERRORS},
    )
    @action(
        detail=True,
        methods=["get"],
        url_path="reception-photos",
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def reception_photos(self, request: Request, pk=None) -> Response:
        photos = self.get_object().reception_photos.select_related("file")
        return Response(ReceptionPhotoSerializer(photos, many=True).data)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Enviar fotografia da recepção (multipart)",
        description=(
            "Permissão: service_orders.manage. Campo `file` (JPEG, PNG ou WEBP, máx. 10 MB) "
            "e `caption`. Máx. 20 por recepção (409 PHOTO_LIMIT_REACHED); recusada depois da "
            "validação (409 RECEPTION_VALIDATED)."
        ),
        request={"multipart/form-data": ReceptionPhotoUploadSerializer},
        responses={201: ReceptionPhotoSerializer, **_ERRORS},
    )
    @reception_photos.mapping.post
    def upload_reception_photo(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = ReceptionPhotoUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        photo = services.add_reception_photo(
            order=order,
            upload=data.validated_data["file"],
            caption=data.validated_data["caption"],
            actor=request.user,
            request=request,
        )
        return Response(ReceptionPhotoSerializer(photo).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    retrieve=extend_schema(tags=[TAG_ORDERS], summary="Metadados da fotografia da recepção"),
)
class ReceptionPhotoViewSet(mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = ReceptionPhotoSerializer
    permission_map = {
        "retrieve": "service_orders.view",
        "content": "service_orders.view",
        "destroy": "service_orders.manage",
    }

    def scoped_queryset(self, user):
        return ReceptionPhoto.objects.filter(
            service_order__in=selectors.orders_for_user(user)
        ).select_related("file", "service_order")

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Conteúdo da fotografia da recepção",
        description="Permissão: service_orders.view. Só para OS visíveis ao perfil.",
        responses={(200, "image/*"): OpenApiTypes.BINARY, **_ERRORS},
    )
    @action(detail=True, methods=["get"])
    def content(self, request: Request, pk=None):
        return file_response(self.get_object().file)

    @extend_schema(
        tags=[TAG_ORDERS],
        summary="Remover fotografia da recepção",
        description="Permissão: service_orders.manage. Só antes de validar a recepção.",
        responses={204: None, **_ERRORS},
    )
    def destroy(self, request: Request, pk=None) -> Response:
        services.remove_reception_photo(photo=self.get_object(), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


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
class TaskViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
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

    def scoped_queryset(self, user):
        queryset = selectors.tasks_for_user(user)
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
            "Permissão: tasks.manage (Administrador, Recepcionista). OS aprovada ou em execução "
            "(409 ORDER_NOT_APPROVED); mecânico activo."
        ),
        request=TaskWriteSerializer,
        responses={201: TaskSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = TaskWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        order = values.pop("service_order")
        visible = selectors.orders_for_user(request.user)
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
            task=self.get_object(), action=action_name, user=request.user, request=request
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


# --- Pedidos de peças --------------------------------------------------------------


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_PART_REQUESTS],
        summary="Listar pedidos de peças",
        description=(
            "Permissão: service_orders.view. O Mecânico vê os pedidos das suas OS. Filtros "
            "`status` (lista com vírgulas), `service_order`."
        ),
        parameters=[
            OpenApiParameter(name, str, required=False) for name in ("status", "service_order")
        ],
    ),
    retrieve=extend_schema(tags=[TAG_PART_REQUESTS], summary="Detalhe do pedido de peças"),
)
class PartRequestViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = PartRequestSerializer
    permission_map = {
        "list": "service_orders.view",
        "retrieve": "service_orders.view",
        "create": "part_requests.create",
        "validate": "part_requests.validate",
        "reserve": "inventory.issue",
        "deliver": "inventory.issue",
        # Quem pediu, o Chefe ou o Armazém (verificado no serviço).
        "cancel": "service_orders.view",
    }

    def scoped_queryset(self, user):
        queryset = selectors.part_requests_for_user(user)
        params = self.request.query_params
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        if params.get("service_order"):
            queryset = queryset.filter(service_order_id=params["service_order"])
        return queryset

    def _respond(self, part_request, code=status.HTTP_200_OK) -> Response:
        fresh = selectors.part_requests_for_user(self.request.user).get(pk=part_request.pk)
        return Response(PartRequestSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG_PART_REQUESTS],
        summary="Pedir peças de uma linha aprovada da OS",
        description=(
            "Permissão: part_requests.create (Mecânico, Chefe, Direcção). A linha tem de estar "
            "ligada a uma peça do stock; não se pede mais do que a quantidade aprovada por "
            "aplicar (409 PART_QUANTITY_EXCEEDED). Pedido do Chefe/Direcção nasce validado."
        ),
        request=PartRequestWriteSerializer,
        responses={201: PartRequestSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = PartRequestWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        order = values.pop("service_order")
        if not selectors.orders_for_user(request.user).filter(pk=order.pk).exists():
            raise serializers.ValidationError({"service_order": ["Registo não encontrado."]})
        part_request = services.create_part_request(
            order=order, actor=request.user, request=request, **values
        )
        return self._respond(part_request, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG_PART_REQUESTS],
        summary="Validar ou rejeitar o pedido (Chefe)",
        description="Permissão: part_requests.validate. Rejeitar exige `note`.",
        request=PartRequestDecisionSerializer,
        responses={200: PartRequestSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def validate(self, request: Request, pk=None) -> Response:
        part_request = self.get_object()
        data = PartRequestDecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        part_request = services.validate_part_request(
            part_request=part_request, actor=request.user, request=request, **data.validated_data
        )
        return self._respond(part_request)

    @extend_schema(
        tags=[TAG_PART_REQUESTS],
        summary="Reservar stock (Armazém)",
        description=(
            "Permissão: inventory.issue. Reserva o stock livre (não reservado para outros "
            "pedidos); sem stock suficiente o pedido fica Sem stock (aguarda compra). "
            "Repetir a reserva de um pedido sem stock volta a verificar."
        ),
        request=None,
        responses={200: PartRequestSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def reserve(self, request: Request, pk=None) -> Response:
        part_request = services.reserve_part_request(
            part_request=self.get_object(), actor=request.user, request=request
        )
        return self._respond(part_request)

    @extend_schema(
        tags=[TAG_PART_REQUESTS],
        summary="Entregar as peças (Armazém)",
        description=(
            "Permissão: inventory.issue. Dá saída de stock na linha da OS. Erros "
            "INSUFFICIENT_STOCK, STOCK_RESERVED, PART_QUANTITY_EXCEEDED, ORDER_NOT_IN_PROGRESS."
        ),
        request=None,
        responses={200: PartRequestSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def deliver(self, request: Request, pk=None) -> Response:
        part_request = services.deliver_part_request(
            part_request=self.get_object(), actor=request.user, request=request
        )
        return self._respond(part_request)

    @extend_schema(
        tags=[TAG_PART_REQUESTS],
        summary="Cancelar o pedido",
        description="Quem pediu, o Chefe ou o Armazém. Liberta a reserva.",
        request=OptionalReasonSerializer,
        responses={200: PartRequestSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk=None) -> Response:
        part_request = self.get_object()
        data = OptionalReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        part_request = services.cancel_part_request(
            part_request=part_request,
            reason=data.validated_data["reason"],
            actor=request.user,
            request=request,
        )
        return self._respond(part_request)
