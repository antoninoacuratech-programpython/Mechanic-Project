from django.db.models import Q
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

from apps.accounts.viewsets import TenantScopedViewSet

from . import services
from .models import Vehicle
from .serializers import (
    MileageReadingSerializer,
    MileageWriteSerializer,
    TransferSerializer,
    VehicleDetailSerializer,
    VehicleSerializer,
    VehicleUpdateSerializer,
    VehicleWriteSerializer,
)

TAG = "Veículos"
_VIEW = "Permissão: vehicles.view (toda a equipa)."
_MANAGE = (
    "Permissão: vehicles.manage (Proprietário, Administrador, Gerente, Recepcionista, "
    "Chefe de oficina)."
)
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED | TENANT_REQUIRED"),
    404: OpenApiResponse(description="NOT_FOUND (inclui veículos de outras empresas)"),
}


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar veículos",
        description=f"{_VIEW} `search`: matrícula, marca, modelo, chassis ou nome do cliente. "
        "`customer=<uuid>` filtra por proprietário.",
        parameters=[
            OpenApiParameter("customer", str, required=False),
            OpenApiParameter("is_active", bool, required=False),
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Detalhe de veículo (com proprietários)",
        description=_VIEW,
        responses={200: VehicleDetailSerializer, **_ERRORS},
    ),
)
class VehicleViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = VehicleSerializer
    ordering_fields = ["plate_normalized", "created_at", "make"]
    ordering = ["plate_normalized"]
    permission_map = {
        "list": "vehicles.view",
        "retrieve": "vehicles.view",
        "create": "vehicles.manage",
        "partial_update": "vehicles.manage",
        "transfer": "vehicles.transfer",
        "mileage": "vehicles.mileage",
        "deactivate": "vehicles.deactivate",
        "activate": "vehicles.deactivate",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = Vehicle.objects.filter(tenant=tenant).select_related("customer")
        if self.action == "retrieve":
            queryset = queryset.prefetch_related("ownerships__customer")
        params = self.request.query_params
        if params.get("customer"):
            queryset = queryset.filter(customer_id=params["customer"])
        if params.get("is_active") in ("true", "false"):
            queryset = queryset.filter(is_active=params["is_active"] == "true")
        term = (params.get("search") or "").strip()
        if term:
            plate = services.normalize_plate(term)
            query = (
                Q(make__icontains=term)
                | Q(model__icontains=term)
                | Q(customer__name__icontains=term)
                | Q(vin__icontains=term.upper())
            )
            if plate:
                query |= Q(plate_normalized__contains=plate)
            queryset = queryset.filter(query)
        return queryset

    def get_serializer_class(self):
        return VehicleDetailSerializer if self.action == "retrieve" else VehicleSerializer

    @extend_schema(
        tags=[TAG],
        summary="Registar veículo",
        description=(
            f"{_MANAGE} `customer` tem de ser cliente activo da empresa "
            "(400 / 409 CUSTOMER_INACTIVE). "
            "409 VEHICLE_PLATE_EXISTS, 409 VEHICLE_VIN_EXISTS."
        ),
        request=VehicleWriteSerializer,
        responses={201: VehicleSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = VehicleWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        vehicle = services.create_vehicle(
            tenant=self.tenant, actor=request.user, request=request, **data.validated_data
        )
        return Response(VehicleSerializer(vehicle).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar veículo",
        description=f"{_MANAGE} O proprietário muda com `transfer`; a quilometragem com `mileage`.",
        request=VehicleUpdateSerializer,
        responses={200: VehicleSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        data = VehicleUpdateSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        vehicle = services.update_vehicle(
            vehicle=self.get_object(), request=request, **data.validated_data
        )
        return Response(VehicleSerializer(vehicle).data)

    @extend_schema(
        tags=[TAG],
        summary="Transferir para outro cliente",
        description="Permissão: vehicles.transfer (Proprietário, Administrador, Gerente, "
        "Recepcionista). Mantém o histórico de proprietários.",
        request=TransferSerializer,
        responses={200: VehicleDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def transfer(self, request: Request, pk=None) -> Response:
        # Primeiro o objecto: um veículo de outra empresa responde 404 antes de
        # qualquer validação do corpo (não revela que existe).
        vehicle = self.get_object()
        data = TransferSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        vehicle = services.transfer_ownership(
            vehicle=vehicle, customer=data.validated_data["customer"], request=request
        )
        vehicle = self.get_queryset().prefetch_related("ownerships__customer").get(pk=vehicle.pk)
        return Response(VehicleDetailSerializer(vehicle).data)

    @extend_schema(
        tags=[TAG],
        summary="Quilometragem: histórico (GET) ou nova leitura (POST)",
        description="Permissão: vehicles.mileage (toda a equipa). Valor inferior ao "
        "actual exige `override_reason` (409 MILEAGE_DECREASE_REQUIRES_REASON).",
        request=MileageWriteSerializer,
        responses={
            200: MileageReadingSerializer(many=True),
            201: MileageReadingSerializer,
            **_ERRORS,
        },
    )
    @action(detail=True, methods=["get", "post"])
    def mileage(self, request: Request, pk=None) -> Response:
        vehicle = self.get_object()
        if request.method == "GET":
            readings = vehicle.mileage_readings.select_related("recorded_by")[:50]
            return Response(MileageReadingSerializer(readings, many=True).data)
        data = MileageWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        reading = services.record_mileage(
            vehicle=vehicle, actor=request.user, request=request, **data.validated_data
        )
        return Response(MileageReadingSerializer(reading).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Desactivar veículo",
        description="Permissão: vehicles.deactivate (Proprietário, Administrador, Gerente).",
        request=None,
        responses={200: VehicleSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk=None) -> Response:
        vehicle = services.set_vehicle_active(
            vehicle=self.get_object(), active=False, request=request
        )
        return Response(VehicleSerializer(vehicle).data)

    @extend_schema(
        tags=[TAG],
        summary="Reactivar veículo",
        description="Permissão: vehicles.deactivate.",
        request=None,
        responses={200: VehicleSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def activate(self, request: Request, pk=None) -> Response:
        vehicle = services.set_vehicle_active(
            vehicle=self.get_object(), active=True, request=request
        )
        return Response(VehicleSerializer(vehicle).data)
