from datetime import timedelta

from django.utils.dateparse import parse_datetime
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
from apps.core.pagination import StandardPagination

from . import selectors, services
from .models import AppointmentStatus
from .serializers import AppointmentSerializer, AppointmentWriteSerializer, TransitionSerializer

TAG = "Agendamentos"
_VIEW = (
    "Permissão: appointments.view (todos excepto Financeiro). Só oficinas acessíveis; "
    "o Mecânico vê apenas os agendamentos a si atribuídos."
)
_MANAGE = (
    "Permissão: appointments.manage (Proprietário, Administrador, Gerente, Recepcionista, "
    "Chefe de oficina)."
)
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED | TENANT_REQUIRED"),
    404: OpenApiResponse(description="NOT_FOUND (inclui outras empresas e oficinas sem acesso)"),
}
MAX_RANGE = timedelta(days=62)


class CalendarPagination(StandardPagination):
    """Uma vista de mês pode ter muitos agendamentos: até 500 por página."""

    max_page_size = 500


def _parse(name: str, raw: str | None):
    if not raw:
        return None
    value = parse_datetime(raw)
    if value is None:
        raise serializers.ValidationError({name: ["Data/hora inválida (ISO 8601)."]})
    return value


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar agendamentos (calendário)",
        description=(
            f"{_VIEW} Intervalo `start_from`/`start_to` (ISO 8601, máx. 62 dias) para as vistas "
            "dia/semana/mês; filtros `workshop`, `mechanic`, `status`, `vehicle`, `customer`. "
            "Ordenados por início; até 500 por página."
        ),
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in (
                "start_from",
                "start_to",
                "workshop",
                "mechanic",
                "status",
                "vehicle",
                "customer",
            )
        ],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de agendamento", description=_VIEW),
)
class AppointmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = AppointmentSerializer
    pagination_class = CalendarPagination
    ordering = ["start_at"]
    permission_map = {
        "list": "appointments.view",
        "retrieve": "appointments.view",
        "create": "appointments.manage",
        "partial_update": "appointments.manage",
        # O cancelamento exige ainda appointments.cancel (verificado no handler).
        "transition": "appointments.manage",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = selectors.appointments_for_membership(tenant=tenant, membership=membership)
        params = self.request.query_params
        start_from = _parse("start_from", params.get("start_from"))
        start_to = _parse("start_to", params.get("start_to"))
        if start_from and start_to and start_to - start_from > MAX_RANGE:
            raise serializers.ValidationError({"start_to": ["Intervalo máximo de 62 dias."]})
        if start_from:
            queryset = queryset.filter(end_at__gt=start_from)
        if start_to:
            queryset = queryset.filter(start_at__lt=start_to)
        for param, field in (
            ("workshop", "workshop_id"),
            ("mechanic", "assigned_mechanic_id"),
            ("vehicle", "vehicle_id"),
            ("customer", "customer_id"),
        ):
            if params.get(param):
                queryset = queryset.filter(**{field: params[param]})
        if params.get("status"):
            queryset = queryset.filter(status__in=params["status"].split(","))
        return queryset.order_by("start_at")

    def _write_data(self, request: Request, partial=False) -> dict:
        data = AppointmentWriteSerializer(
            data=request.data, partial=partial, context={"request": request}
        )
        data.is_valid(raise_exception=True)
        return dict(data.validated_data)

    def _respond(self, appointment, code=status.HTTP_200_OK) -> Response:
        appointment = self.get_queryset().get(pk=appointment.pk)
        return Response(AppointmentSerializer(appointment).data, status=code)

    @extend_schema(
        tags=[TAG],
        summary="Criar agendamento",
        description=(
            f"{_MANAGE} O veículo tem de pertencer ao cliente e o responsável à oficina. "
            "409 APPOINTMENT_CONFLICTS (sobreposição, ausência ou fora do horário do "
            "responsável — `details.conflicts`): reenviar com `confirm_conflicts: true`."
        ),
        request=AppointmentWriteSerializer,
        responses={201: AppointmentSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        appointment = services.create_appointment(
            membership=self.membership,
            actor=request.user,
            request=request,
            **self._write_data(request),
        )
        return self._respond(appointment, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar / reagendar",
        description=(
            f"{_MANAGE} Só em Agendado/Confirmado (409 APPOINTMENT_LOCKED). Mudar horário ou "
            "responsável volta a verificar conflitos."
        ),
        request=AppointmentWriteSerializer(partial=True),
        responses={200: AppointmentSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        appointment = services.update_appointment(
            appointment=self.get_object(),
            membership=self.membership,
            request=request,
            **self._write_data(request, partial=True),
        )
        return self._respond(appointment)

    @extend_schema(
        tags=[TAG],
        summary="Mudar estado",
        description=(
            f"{_MANAGE} Transições: Agendado → Confirmado → Em atendimento → Concluído; de "
            "Agendado/Confirmado para Cancelado (exige `reason` e appointments.cancel) ou Não "
            "compareceu (só após a hora marcada). 409 INVALID_TRANSITION."
        ),
        request=TransitionSerializer,
        responses={200: AppointmentSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def transition(self, request: Request, pk=None) -> Response:
        appointment = self.get_object()
        data = TransitionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        to = data.validated_data["to"]
        if to == AppointmentStatus.CANCELADO and not has_permission(
            self.membership.role, "appointments.cancel"
        ):
            raise PermissionDenied("Não tem permissão para cancelar agendamentos.")
        appointment = services.transition(
            appointment=appointment, to=to, reason=data.validated_data["reason"], request=request
        )
        return self._respond(appointment)
