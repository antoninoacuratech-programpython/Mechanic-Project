from django.db.models import Prefetch, Q, Subquery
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

from apps.accounts.permissions_registry import has_permission
from apps.accounts.viewsets import ScopedViewSet

from . import selectors, services
from .models import Absence, Mechanic, MechanicSpecialty, Specialty
from .serializers import (
    AbsenceSerializer,
    AbsenceWriteSerializer,
    CandidateSerializer,
    MechanicSerializer,
    MechanicWriteSerializer,
    ScheduleSlotSerializer,
    ScheduleWriteSerializer,
    SpecialtySerializer,
    SpecialtyWriteSerializer,
)

TAG = "Mecânicos"
_VIEW = "Permissão: mechanics.view (toda a equipa)."
_MANAGE = "Permissão: mechanics.manage (Administrador)."
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED"),
    404: OpenApiResponse(description="NOT_FOUND"),
}


class _CostContextMixin:
    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = getattr(self.request, "user", None)
        context["show_cost"] = bool(
            user and user.is_authenticated and has_permission(user.role, "mechanics.cost")
        )
        return context


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar mecânicos",
        description=(
            f"{_VIEW} Filtros: `search` (nome, telefone, n.º), `specialty`, "
            "`is_active`. `hourly_cost` só aparece com mechanics.cost (Administrador)."
        ),
        parameters=[
            OpenApiParameter("specialty", str, required=False),
            OpenApiParameter("is_active", bool, required=False),
        ],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de mecânico", description=_VIEW),
)
class MechanicViewSet(
    _CostContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet
):
    serializer_class = MechanicSerializer
    ordering = ["full_name"]
    permission_map = {
        "list": "mechanics.view",
        "retrieve": "mechanics.view",
        "create": "mechanics.manage",
        "partial_update": "mechanics.manage",
        "candidates": "mechanics.manage",
        "schedule": "mechanics.view",
        "set_schedule": "mechanics.manage",
        "deactivate": "mechanics.deactivate",
        "activate": "mechanics.deactivate",
    }

    def scoped_queryset(self, user):
        queryset = selectors.mechanics_queryset().prefetch_related(
            Prefetch("skills", queryset=MechanicSpecialty.objects.select_related("specialty"))
        )
        params = self.request.query_params
        if params.get("specialty"):
            # Subconsulta em vez de JOIN: não repete mecânicos (dispensa DISTINCT).
            with_specialty = MechanicSpecialty.objects.filter(
                specialty_id=params["specialty"]
            ).values("mechanic_id")
            queryset = queryset.filter(id__in=Subquery(with_specialty))
        if params.get("is_active") in ("true", "false"):
            queryset = queryset.filter(is_active=params["is_active"] == "true")
        term = (params.get("search") or "").strip()
        if term:
            digits = "".join(ch for ch in term if ch.isdigit())
            query = Q(full_name__icontains=term) | Q(employee_code__iexact=term)
            if len(digits) >= 3:
                query |= Q(phone__contains=digits)
            queryset = queryset.filter(query)
        return queryset

    def _write_data(self, request: Request, partial=False) -> dict:
        data = MechanicWriteSerializer(
            data=request.data, partial=partial, context={"request": request}
        )
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        # Sem mechanics.cost o custo é ignorado (nem se vê, nem se altera).
        if not self.get_serializer_context()["show_cost"]:
            values.pop("hourly_cost", None)
        return values

    def _respond(self, mechanic: Mechanic, code=status.HTTP_200_OK) -> Response:
        mechanic = self.get_queryset().get(pk=mechanic.pk)
        return Response(self.get_serializer(mechanic).data, status=code)

    @extend_schema(
        tags=[TAG],
        summary="Registar mecânico",
        description=(
            f"{_MANAGE} `user` (opcional) tem de ser um utilizador activo com perfil "
            "Mecânico; 409 MECHANIC_USER_LINKED se já tiver ficha. "
            "409 MECHANIC_CODE_EXISTS (n.º de funcionário repetido)."
        ),
        request=MechanicWriteSerializer,
        responses={201: MechanicSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        mechanic = services.create_mechanic(request=request, **self._write_data(request))
        return self._respond(mechanic, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar mecânico",
        description=f"{_MANAGE} `specialties`, se enviado, substitui a lista completa.",
        request=MechanicWriteSerializer(partial=True),
        responses={200: MechanicSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        mechanic = services.update_mechanic(
            mechanic=self.get_object(),
            request=request,
            **self._write_data(request, partial=True),
        )
        return self._respond(mechanic)

    @extend_schema(
        tags=[TAG],
        summary="Utilizadores que podem ser ligados a um mecânico",
        description=f"{_MANAGE} Utilizadores activos com perfil Mecânico, ainda sem ficha.",
        responses={200: CandidateSerializer(many=True)},
    )
    @action(detail=False, methods=["get"])
    def candidates(self, request: Request) -> Response:
        users = selectors.linkable_users()
        return Response(CandidateSerializer(users, many=True).data)

    @extend_schema(
        tags=[TAG],
        summary="Horário semanal",
        description=f"{_VIEW} Dias: 0 = segunda-feira … 6 = domingo.",
        responses={200: ScheduleSlotSerializer(many=True), **_ERRORS},
    )
    @action(detail=True, methods=["get"])
    def schedule(self, request: Request, pk=None) -> Response:
        mechanic = self.get_object()
        return Response(ScheduleSlotSerializer(mechanic.schedule.all(), many=True).data)

    @extend_schema(
        tags=[TAG],
        summary="Substituir horário semanal",
        description=(
            f"{_MANAGE} Substitui todos os períodos. 400 SCHEDULE_OVERLAP (sobreposição no "
            "mesmo dia) ou SCHEDULE_INVALID (fim antes do início)."
        ),
        request=ScheduleWriteSerializer,
        responses={200: ScheduleSlotSerializer(many=True), **_ERRORS},
    )
    @schedule.mapping.put
    def set_schedule(self, request: Request, pk=None) -> Response:
        mechanic = self.get_object()
        data = ScheduleWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        slots = services.set_schedule(
            mechanic=mechanic, slots=data.validated_data["slots"], request=request
        )
        return Response(ScheduleSlotSerializer(slots, many=True).data)

    @extend_schema(
        tags=[TAG],
        summary="Desactivar mecânico",
        description="Permissão: mechanics.deactivate (Administrador).",
        request=None,
        responses={200: MechanicSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk=None) -> Response:
        mechanic = services.set_mechanic_active(
            mechanic=self.get_object(), active=False, request=request
        )
        return self._respond(mechanic)

    @extend_schema(
        tags=[TAG],
        summary="Reactivar mecânico",
        description="Permissão: mechanics.deactivate.",
        request=None,
        responses={200: MechanicSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def activate(self, request: Request, pk=None) -> Response:
        mechanic = services.set_mechanic_active(
            mechanic=self.get_object(), active=True, request=request
        )
        return self._respond(mechanic)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar ausências",
        description=f"{_VIEW} Filtros: `mechanic`, `from` e `to` (ISO 8601, intervalo).",
        parameters=[
            OpenApiParameter("mechanic", str, required=False),
            OpenApiParameter("from", str, required=False),
            OpenApiParameter("to", str, required=False),
        ],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de ausência", description=_VIEW),
)
class AbsenceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = AbsenceSerializer
    permission_map = {
        "list": "mechanics.view",
        "retrieve": "mechanics.view",
        "create": "mechanics.absences",
        "destroy": "mechanics.absences",
    }

    def scoped_queryset(self, user):
        queryset = Absence.objects.all()
        params = self.request.query_params
        if params.get("mechanic"):
            queryset = queryset.filter(mechanic_id=params["mechanic"])
        if params.get("from"):
            queryset = queryset.filter(end_at__gt=params["from"])
        if params.get("to"):
            queryset = queryset.filter(start_at__lt=params["to"])
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Registar ausência",
        description=(
            "Permissão: mechanics.absences (Administrador). 409 ABSENCE_OVERLAP "
            "(sobreposição) ou MECHANIC_INACTIVE."
        ),
        request=AbsenceWriteSerializer,
        responses={201: AbsenceSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = AbsenceWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        mechanic = values.pop("mechanic")
        absence = services.add_absence(
            mechanic=mechanic, actor=request.user, request=request, **values
        )
        return Response(AbsenceSerializer(absence).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Remover ausência",
        description="Permissão: mechanics.absences.",
        responses={204: None, **_ERRORS},
    )
    def destroy(self, request: Request, pk=None) -> Response:
        services.remove_absence(absence=self.get_object(), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar especialidades",
        description="Permissão: mechanics.view. Filtro `is_active`.",
        parameters=[OpenApiParameter("is_active", bool, required=False)],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de especialidade"),
)
class SpecialtyViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = SpecialtySerializer
    ordering = ["name"]
    permission_map = {
        "list": "mechanics.view",
        "retrieve": "mechanics.view",
        "create": "specialties.manage",
        "partial_update": "specialties.manage",
    }

    def scoped_queryset(self, user):
        queryset = Specialty.objects.all()
        if self.request.query_params.get("is_active") in ("true", "false"):
            queryset = queryset.filter(is_active=self.request.query_params["is_active"] == "true")
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Criar especialidade",
        description="Permissão: specialties.manage (Administrador). 409 SPECIALTY_EXISTS.",
        request=SpecialtyWriteSerializer,
        responses={201: SpecialtySerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = SpecialtyWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        specialty = services.create_specialty(name=data.validated_data["name"], request=request)
        return Response(SpecialtySerializer(specialty).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar / desactivar especialidade",
        description="Permissão: specialties.manage.",
        request=SpecialtyWriteSerializer(partial=True),
        responses={200: SpecialtySerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        data = SpecialtyWriteSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        specialty = services.update_specialty(
            specialty=self.get_object(), request=request, **data.validated_data
        )
        return Response(SpecialtySerializer(specialty).data)
