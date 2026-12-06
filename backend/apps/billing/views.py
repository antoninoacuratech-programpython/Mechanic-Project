from datetime import date

from django.db.models import Prefetch, Q
from django.utils import timezone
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

from . import services
from .models import Invoice, Payment
from .serializers import (
    CashSummarySerializer,
    CreditSerializer,
    DebtSerializer,
    FiscalNumberSerializer,
    InvoiceDetailSerializer,
    InvoiceIssueSerializer,
    InvoiceReasonSerializer,
    InvoiceSerializer,
    PaymentSerializer,
    PaymentWriteSerializer,
)

TAG = "Facturação e caixa"
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED"),
    404: OpenApiResponse(description="NOT_FOUND"),
}


def _detail_queryset(queryset):
    return queryset.select_related(
        "service_order",
        "issued_by",
        "credit_authorized_by",
        "cancelled_by",
        "replaces",
        "replaced_by",
    ).prefetch_related(
        "lines",
        Prefetch(
            "payments",
            queryset=Payment.objects.select_related(
                "received_by", "reversed_by", "invoice__service_order"
            ),
        ),
    )


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar documentos de cobrança",
        description=(
            "Permissão: billing.view. Filtros `status` (lista com vírgulas), `service_order`, "
            "`customer`, `search` (número, n.º fiscal, cliente, matrícula, OS)."
        ),
        parameters=[
            OpenApiParameter(n, str, required=False)
            for n in ("status", "service_order", "customer", "search")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Detalhe do documento (linhas, pagamentos)",
        responses={200: InvoiceDetailSerializer, **_ERRORS},
    ),
)
class InvoiceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = InvoiceSerializer
    permission_map = {
        "list": "billing.view",
        "retrieve": "billing.view",
        "debts": "billing.view",
        "create": "billing.issue",
        "fiscal_number": "billing.issue",
        "pay": "billing.receive",
        "credit": "billing.credit",
        "cancel": "billing.cancel",
    }

    def scoped_queryset(self, user):
        queryset = Invoice.objects.select_related("service_order")
        if self.action == "retrieve":
            return _detail_queryset(queryset)
        params = self.request.query_params
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        if params.get("service_order"):
            queryset = queryset.filter(service_order_id=params["service_order"])
        if params.get("customer"):
            queryset = queryset.filter(customer_id=params["customer"])
        if params.get("search"):
            term = params["search"].strip()
            queryset = queryset.filter(
                Q(number__icontains=term)
                | Q(fiscal_number__icontains=term)
                | Q(customer_name__icontains=term)
                | Q(vehicle_plate__icontains=term)
                | Q(service_order__number__icontains=term)
            )
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return InvoiceDetailSerializer
        return InvoiceSerializer

    def _detail(self, invoice, code=status.HTTP_200_OK) -> Response:
        fresh = _detail_queryset(Invoice.objects.all()).get(pk=invoice.pk)
        return Response(InvoiceDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG],
        summary="Emitir documento de cobrança da OS",
        description=(
            "Permissão: billing.issue. Documento interno, não fiscal, com retrato das linhas "
            "da OS. Só OS concluídas. Número `DC-<ANO>-<NNNNNN>`. 409 ORDER_NOT_COMPLETED, "
            "INVOICE_EXISTS, INVOICE_EMPTY. Depois de uma anulação, o novo documento "
            "substitui o anulado (rectificação)."
        ),
        request=InvoiceIssueSerializer,
        responses={201: InvoiceDetailSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = InvoiceIssueSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        order = values.pop("service_order")
        invoice = services.issue_invoice(order=order, actor=request.user, request=request, **values)
        return self._detail(invoice, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Registar o n.º da factura do software certificado",
        description="Permissão: billing.issue.",
        request=FiscalNumberSerializer,
        responses={200: InvoiceDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"], url_path="fiscal-number")
    def fiscal_number(self, request: Request, pk=None) -> Response:
        data = FiscalNumberSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invoice = services.set_fiscal_number(
            invoice=self.get_object(), actor=request.user, request=request, **data.validated_data
        )
        return self._detail(invoice)

    @extend_schema(
        tags=[TAG],
        summary="Receber pagamento (parcial ou total)",
        description=(
            "Permissão: billing.receive. Gera o recibo `RC-<ANO>-<NNNNNN>`. "
            "409 INVOICE_NOT_OPEN, PAYMENT_EXCEEDS_BALANCE."
        ),
        request=PaymentWriteSerializer,
        responses={201: InvoiceDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def pay(self, request: Request, pk=None) -> Response:
        data = PaymentWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = services.register_payment(
            invoice=self.get_object(), actor=request.user, request=request, **data.validated_data
        )
        return self._detail(payment.invoice, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Autorizar entrega a crédito",
        description=(
            "Permissão: billing.credit (Direcção). O veículo pode ser entregue com saldo "
            "em dívida; motivo obrigatório."
        ),
        request=CreditSerializer,
        responses={200: InvoiceDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def credit(self, request: Request, pk=None) -> Response:
        data = CreditSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invoice = services.authorize_credit(
            invoice=self.get_object(), actor=request.user, request=request, **data.validated_data
        )
        return self._detail(invoice)

    @extend_schema(
        tags=[TAG],
        summary="Anular documento",
        description=(
            "Permissão: billing.cancel (Direcção). Motivo obrigatório; com pagamentos válidos "
            "responde 409 INVOICE_HAS_PAYMENTS (estornar primeiro). O documento fica, anulado."
        ),
        request=InvoiceReasonSerializer,
        responses={200: InvoiceDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk=None) -> Response:
        data = InvoiceReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invoice = services.cancel_invoice(
            invoice=self.get_object(), actor=request.user, request=request, **data.validated_data
        )
        return self._detail(invoice)

    @extend_schema(
        tags=[TAG],
        summary="Dívidas por cliente",
        description="Permissão: billing.view. Documentos por pagar ou pagos em parte.",
        responses={200: DebtSerializer(many=True)},
    )
    @action(detail=False, methods=["get"])
    def debts(self, request: Request) -> Response:
        return Response(DebtSerializer(services.debts_by_customer(), many=True).data)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar pagamentos (recibos)",
        description=(
            "Permissão: billing.view. Filtros `date` (AAAA-MM-DD, dia do recebimento), "
            "`invoice`, `method`, `search` (recibo, documento, cliente)."
        ),
        parameters=[
            OpenApiParameter(n, str, required=False)
            for n in ("date", "invoice", "method", "search")
        ],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Recibo"),
)
class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = PaymentSerializer
    permission_map = {
        "list": "billing.view",
        "retrieve": "billing.view",
        "summary": "billing.view",
        "reverse": "billing.reverse",
    }

    def scoped_queryset(self, user):
        queryset = Payment.objects.select_related(
            "invoice__service_order", "received_by", "reversed_by"
        )
        params = self.request.query_params
        day = _parse_date(params.get("date"))
        if day:
            queryset = queryset.filter(received_at__date=day)
        if params.get("invoice"):
            queryset = queryset.filter(invoice_id=params["invoice"])
        if params.get("method"):
            queryset = queryset.filter(method=params["method"])
        if params.get("search"):
            term = params["search"].strip()
            queryset = queryset.filter(
                Q(number__icontains=term)
                | Q(invoice__number__icontains=term)
                | Q(invoice__customer_name__icontains=term)
            )
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Estornar pagamento",
        description=(
            "Permissão: billing.reverse (Direcção). O recibo fica, marcado como estornado; "
            "o saldo do documento volta a abrir. 409 PAYMENT_ALREADY_REVERSED."
        ),
        request=InvoiceReasonSerializer,
        responses={200: PaymentSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def reverse(self, request: Request, pk=None) -> Response:
        data = InvoiceReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = services.reverse_payment(
            payment=self.get_object(), actor=request.user, request=request, **data.validated_data
        )
        fresh = self.scoped_queryset(request.user).get(pk=payment.pk)
        return Response(PaymentSerializer(fresh).data)

    @extend_schema(
        tags=[TAG],
        summary="Fecho de caixa do dia",
        description="Permissão: billing.view. `date` (AAAA-MM-DD; hoje por omissão).",
        parameters=[OpenApiParameter("date", str, required=False)],
        responses={200: CashSummarySerializer},
    )
    @action(detail=False, methods=["get"])
    def summary(self, request: Request) -> Response:
        day = _parse_date(request.query_params.get("date")) or timezone.localdate()
        return Response(CashSummarySerializer(services.cash_summary(day)).data)
