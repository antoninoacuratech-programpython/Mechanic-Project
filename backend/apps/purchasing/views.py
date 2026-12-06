from django.db.models import Prefetch, Q
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.viewsets import ScopedViewSet
from apps.service_orders.models import PartRequest

from . import services
from .models import GoodsReceipt, PurchaseOrder, PurchaseOrderItem, Supplier
from .serializers import (
    GoodsReceiveSerializer,
    PurchaseCancelSerializer,
    PurchaseDecisionSerializer,
    PurchaseOrderDetailSerializer,
    PurchaseOrderSerializer,
    PurchaseOrderUpdateSerializer,
    PurchaseOrderWriteSerializer,
    ReceiptSerializer,
    SupplierSerializer,
    SupplierWriteSerializer,
)

TAG_SUPPLIERS = "Fornecedores"
TAG_PURCHASES = "Compras"
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED"),
    404: OpenApiResponse(description="NOT_FOUND"),
}


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_SUPPLIERS],
        summary="Listar fornecedores",
        description="Permissão: suppliers.view. Filtros `search` (nome, NIF), `is_active`.",
        parameters=[OpenApiParameter(n, str, required=False) for n in ("search", "is_active")],
    ),
    retrieve=extend_schema(tags=[TAG_SUPPLIERS], summary="Detalhe do fornecedor"),
)
class SupplierViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = SupplierSerializer
    permission_map = {
        "list": "suppliers.view",
        "retrieve": "suppliers.view",
        "create": "suppliers.manage",
        "partial_update": "suppliers.manage",
    }

    def scoped_queryset(self, user):
        queryset = Supplier.objects.all()
        params = self.request.query_params
        if params.get("search"):
            term = params["search"].strip()
            queryset = queryset.filter(Q(name__icontains=term) | Q(nif__icontains=term))
        if params.get("is_active") in ("true", "false"):
            queryset = queryset.filter(is_active=params["is_active"] == "true")
        return queryset

    @extend_schema(
        tags=[TAG_SUPPLIERS],
        summary="Registar fornecedor",
        description="Permissão: suppliers.manage. 409 SUPPLIER_NIF_EXISTS.",
        request=SupplierWriteSerializer,
        responses={201: SupplierSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = SupplierWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        supplier = services.save_supplier(request=request, **data.validated_data)
        return Response(SupplierSerializer(supplier).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG_SUPPLIERS],
        summary="Editar / desactivar fornecedor",
        request=SupplierWriteSerializer(partial=True),
        responses={200: SupplierSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        supplier = self.get_object()
        data = SupplierWriteSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        services.save_supplier(supplier=supplier, request=request, **data.validated_data)
        return Response(SupplierSerializer(supplier).data)


def _detail_queryset(queryset):
    return queryset.select_related(
        "supplier", "created_by", "submitted_by", "decided_by"
    ).prefetch_related(
        Prefetch(
            "items",
            queryset=PurchaseOrderItem.objects.select_related("part").prefetch_related(
                Prefetch(
                    "part_requests",
                    queryset=PartRequest.objects.select_related("service_order"),
                )
            ),
        ),
        Prefetch(
            "receipts",
            queryset=GoodsReceipt.objects.select_related("received_by").prefetch_related(
                "items__order_item__part"
            ),
        ),
    )


@extend_schema_view(
    list=extend_schema(
        tags=[TAG_PURCHASES],
        summary="Listar pedidos de compra",
        description=(
            "Permissão: purchases.view. Filtros `status` (lista com vírgulas), `supplier`, "
            "`search` (número, fornecedor)."
        ),
        parameters=[
            OpenApiParameter(n, str, required=False) for n in ("status", "supplier", "search")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG_PURCHASES],
        summary="Detalhe do pedido de compra (linhas, recepções)",
        responses={200: PurchaseOrderDetailSerializer, **_ERRORS},
    ),
)
class PurchaseOrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = PurchaseOrderSerializer
    permission_map = {
        "list": "purchases.view",
        "retrieve": "purchases.view",
        "create": "purchases.manage",
        "partial_update": "purchases.manage",
        "submit": "purchases.manage",
        "decide": "purchases.approve",
        "cancel": "purchases.manage",
        "receive": "purchases.receive",
    }

    def scoped_queryset(self, user):
        queryset = PurchaseOrder.objects.select_related("supplier")
        if self.action == "retrieve":
            queryset = _detail_queryset(queryset)
        params = self.request.query_params
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        if params.get("supplier"):
            queryset = queryset.filter(supplier_id=params["supplier"])
        if params.get("search"):
            term = params["search"].strip()
            queryset = queryset.filter(
                Q(number__icontains=term) | Q(supplier__name__icontains=term)
            )
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return PurchaseOrderDetailSerializer
        return PurchaseOrderSerializer

    def _detail(self, order, code=status.HTTP_200_OK) -> Response:
        fresh = _detail_queryset(PurchaseOrder.objects.all()).get(pk=order.pk)
        return Response(PurchaseOrderDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG_PURCHASES],
        summary="Criar pedido de compra (rascunho)",
        description=(
            "Permissão: purchases.manage. `items` (`part`, `quantity`, `unit_cost`; custo médio "
            "por omissão) e/ou `part_requests` (pedidos de peças Sem stock, que ficam ligados "
            "e são reservados quando a mercadoria chega). Número `PC-<ANO>-<NNNNNN>`."
        ),
        request=PurchaseOrderWriteSerializer,
        responses={201: PurchaseOrderDetailSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = PurchaseOrderWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        values["part_requests"] = [r.pk for r in values.get("part_requests", [])]
        order = services.create_purchase_order(actor=request.user, request=request, **values)
        return self._detail(order, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG_PURCHASES],
        summary="Editar rascunho",
        description="Permissão: purchases.manage. `items` substitui as linhas.",
        request=PurchaseOrderUpdateSerializer,
        responses={200: PurchaseOrderDetailSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = PurchaseOrderUpdateSerializer(
            data=request.data, partial=True, context={"request": request}
        )
        data.is_valid(raise_exception=True)
        services.update_purchase_order(order=order, request=request, **data.validated_data)
        return self._detail(order)

    @extend_schema(
        tags=[TAG_PURCHASES],
        summary="Submeter para aprovação",
        description="Permissão: purchases.manage. 409 PURCHASE_EMPTY.",
        request=None,
        responses={200: PurchaseOrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk=None) -> Response:
        order = services.submit_purchase_order(
            order=self.get_object(), actor=request.user, request=request
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_PURCHASES],
        summary="Aprovar ou rejeitar (Direcção)",
        description=(
            "Permissão: purchases.approve. Quem criou ou submeteu não decide "
            "(403 SELF_APPROVAL_NOT_ALLOWED). Rejeitar exige `note`."
        ),
        request=PurchaseDecisionSerializer,
        responses={200: PurchaseOrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def decide(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = PurchaseDecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.decide_purchase_order(
            order=order, actor=request.user, request=request, **data.validated_data
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_PURCHASES],
        summary="Cancelar",
        description="Permissão: purchases.manage. Antes de qualquer recepção; exige `reason`.",
        request=PurchaseCancelSerializer,
        responses={200: PurchaseOrderDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = PurchaseCancelSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.cancel_purchase_order(
            order=order, reason=data.validated_data["reason"], actor=request.user, request=request
        )
        return self._detail(order)

    @extend_schema(
        tags=[TAG_PURCHASES],
        summary="Receber mercadoria (entrada em stock)",
        description=(
            "Permissão: purchases.receive. Pedido aprovado ou recebido em parte. `lines` "
            "(`item`, `quantity`, `unit_cost`), `supplier_document`. Actualiza o custo médio; "
            "os pedidos de peças ligados são reservados. 409 RECEIPT_QUANTITY_EXCEEDED."
        ),
        request=GoodsReceiveSerializer,
        responses={201: ReceiptSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def receive(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        data = GoodsReceiveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        receipt = services.receive_goods(
            order=order, actor=request.user, request=request, **data.validated_data
        )
        return Response(ReceiptSerializer(receipt).data, status=status.HTTP_201_CREATED)
