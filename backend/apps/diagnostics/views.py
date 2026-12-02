from django.db.models import Q
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.viewsets import ScopedViewSet
from apps.appointments.selectors import appointments_for_user
from apps.files.services import file_response
from apps.vehicles.services import normalize_plate

from . import selectors, services
from .models import InspectionTemplate
from .serializers import (
    DiagnosticCreateSerializer,
    DiagnosticDetailSerializer,
    DiagnosticSerializer,
    DiagnosticUpdateSerializer,
    InspectionTemplateSerializer,
    PhotoSerializer,
    PhotoUploadSerializer,
    TemplateWriteSerializer,
)

TAG = "Diagnósticos"
_VIEW = (
    "Permissão: diagnostics.view (todos os perfis). O Mecânico vê apenas os diagnósticos "
    "que realiza."
)
_MANAGE = (
    "Permissão: diagnostics.manage (Administrador, Recepcionista, Mecânico — este sempre em "
    "seu nome)."
)
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED"),
    404: OpenApiResponse(description="NOT_FOUND (inclui registos fora do âmbito do perfil)"),
}


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar diagnósticos",
        description=f"{_VIEW} Filtros: `status`, `vehicle`, `customer`, `search` "
        "(matrícula ou nome do cliente).",
        parameters=[
            OpenApiParameter(name, str, required=False)
            for name in ("status", "vehicle", "customer")
        ],
    ),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Detalhe (checklist, problemas, sintomas, fotos)",
        description=_VIEW,
        responses={200: DiagnosticDetailSerializer, **_ERRORS},
    ),
)
class DiagnosticViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = DiagnosticSerializer
    permission_map = {
        "list": "diagnostics.view",
        "retrieve": "diagnostics.view",
        "create": "diagnostics.manage",
        "partial_update": "diagnostics.manage",
        "conclude": "diagnostics.manage",
        "reopen": "diagnostics.reopen",
        "photos": "diagnostics.view",
        "upload_photo": "diagnostics.manage",
    }

    def scoped_queryset(self, user):
        queryset = selectors.diagnostics_for_user(user)
        # Detalhes só para a leitura do detalhe: nas escritas, `initial()` resolve o
        # objecto (âmbito/404) sem eles e `_detail()` prefetcha-os uma vez para a resposta.
        if self.action == "retrieve":
            queryset = selectors.with_details(queryset)
        params = self.request.query_params
        for param, field in (
            ("status", "status"),
            ("vehicle", "vehicle_id"),
            ("customer", "customer_id"),
        ):
            if params.get(param):
                queryset = queryset.filter(**{field: params[param]})
        term = (params.get("search") or "").strip()
        if term:
            query = Q(customer__name__icontains=term)
            plate = normalize_plate(term)
            if plate:
                query |= Q(vehicle__plate_normalized__contains=plate)
            queryset = queryset.filter(query)
        return queryset

    def get_serializer_class(self):
        return DiagnosticDetailSerializer if self.action == "retrieve" else DiagnosticSerializer

    def _detail(self, diagnostic, code=status.HTTP_200_OK) -> Response:
        fresh = selectors.with_details(self.get_queryset()).get(pk=diagnostic.pk)
        return Response(DiagnosticDetailSerializer(fresh).data, status=code)

    @extend_schema(
        tags=[TAG],
        summary="Abrir diagnóstico (recepção técnica)",
        description=(
            f"{_MANAGE} Com `appointment`, cliente/veículo/técnico vêm do agendamento, "
            "que passa a Em atendimento (409 APPOINTMENT_ALREADY_DIAGNOSED). A quilometragem de "
            "entrada fica no histórico do veículo: valor inferior ao actual exige "
            "`mileage_override_reason` (409 MILEAGE_DECREASE_REQUIRES_REASON). Um Mecânico sem "
            "perfil activo recebe 409 MECHANIC_PROFILE_REQUIRED."
        ),
        request=DiagnosticCreateSerializer,
        responses={201: DiagnosticDetailSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = DiagnosticCreateSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        appointment = data.validated_data.get("appointment")
        if (
            appointment is not None
            and request.user.role == Role.MECHANIC
            and not appointments_for_user(request.user).filter(pk=appointment.pk).exists()
        ):
            # O Mecânico só atende os seus agendamentos (não "rouba" o de um colega).
            raise ValidationError({"appointment": ["Registo não encontrado."]})
        diagnostic = services.create_diagnostic(
            user=request.user, actor=request.user, request=request, **data.validated_data
        )
        return self._detail(diagnostic, status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Actualizar diagnóstico",
        description=(
            f"{_MANAGE} Só em curso (409 DIAGNOSTIC_LOCKED). `symptoms`, `findings` e `results` "
            "substituem as listas completas; `results` só aceita itens da checklist do "
            "diagnóstico."
        ),
        request=DiagnosticUpdateSerializer,
        responses={200: DiagnosticDetailSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        diagnostic = self.get_object()
        data = DiagnosticUpdateSerializer(
            data=request.data, partial=True, context={"request": request}
        )
        data.is_valid(raise_exception=True)
        services.update_diagnostic(
            diagnostic=diagnostic,
            user=request.user,
            request=request,
            **data.validated_data,
        )
        return self._detail(diagnostic)

    @extend_schema(
        tags=[TAG],
        summary="Concluir diagnóstico",
        description=f"{_MANAGE} Exige `technical_diagnosis` preenchido.",
        request=None,
        responses={200: DiagnosticDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def conclude(self, request: Request, pk=None) -> Response:
        return self._detail(services.conclude(diagnostic=self.get_object(), request=request))

    @extend_schema(
        tags=[TAG],
        summary="Reabrir diagnóstico concluído",
        description="Permissão: diagnostics.reopen (Administrador).",
        request=None,
        responses={200: DiagnosticDetailSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def reopen(self, request: Request, pk=None) -> Response:
        return self._detail(services.reopen(diagnostic=self.get_object(), request=request))

    @extend_schema(
        tags=[TAG],
        summary="Fotografias do diagnóstico",
        description=_VIEW,
        responses={200: PhotoSerializer(many=True), **_ERRORS},
    )
    @action(detail=True, methods=["get"], parser_classes=[MultiPartParser, FormParser])
    def photos(self, request: Request, pk=None) -> Response:
        photos = self.get_object().photos.select_related("file")
        return Response(PhotoSerializer(photos, many=True).data)

    @extend_schema(
        tags=[TAG],
        summary="Enviar fotografia (multipart)",
        description=(
            f"{_MANAGE} Campo `file` (JPEG, PNG ou WEBP, verificado pelo conteúdo, máx. 10 MB) e "
            "`caption`. Máx. 20 por diagnóstico (409 PHOTO_LIMIT_REACHED)."
        ),
        request={"multipart/form-data": PhotoUploadSerializer},
        responses={201: PhotoSerializer, **_ERRORS},
    )
    @photos.mapping.post
    def upload_photo(self, request: Request, pk=None) -> Response:
        diagnostic = self.get_object()
        data = PhotoUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        photo = services.add_photo(
            diagnostic=diagnostic,
            upload=data.validated_data["file"],
            caption=data.validated_data["caption"],
            actor=request.user,
            request=request,
        )
        return Response(PhotoSerializer(photo).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar fotografias",
        description=f"{_VIEW} Filtro `diagnostic`.",
        parameters=[OpenApiParameter("diagnostic", str, required=False)],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Metadados da fotografia", description=_VIEW),
)
class DiagnosticPhotoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = PhotoSerializer
    permission_map = {
        "list": "diagnostics.view",
        "retrieve": "diagnostics.view",
        "content": "diagnostics.view",
        "destroy": "diagnostics.manage",
    }

    def scoped_queryset(self, user):
        queryset = selectors.photos_for_user(user)
        if self.request.query_params.get("diagnostic"):
            queryset = queryset.filter(diagnostic_id=self.request.query_params["diagnostic"])
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Conteúdo da fotografia",
        description=(
            f"{_VIEW} Devolve a imagem só depois de verificar a permissão e o âmbito do perfil "
            "(06_SECURITY.md T7)."
        ),
        responses={(200, "image/*"): OpenApiTypes.BINARY, **_ERRORS},
    )
    @action(detail=True, methods=["get"])
    def content(self, request: Request, pk=None):
        return file_response(self.get_object().file)

    @extend_schema(
        tags=[TAG],
        summary="Remover fotografia",
        description=f"{_MANAGE} Só com o diagnóstico em curso.",
        responses={204: None, **_ERRORS},
    )
    def destroy(self, request: Request, pk=None) -> Response:
        services.remove_photo(photo=self.get_object(), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary="Listar checklists", description=_VIEW),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de checklist", description=_VIEW),
)
class InspectionTemplateViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, ScopedViewSet):
    serializer_class = InspectionTemplateSerializer
    permission_map = {
        "list": "diagnostics.view",
        "retrieve": "diagnostics.view",
        "create": "inspection_templates.manage",
        "partial_update": "inspection_templates.manage",
    }

    def scoped_queryset(self, user):
        return InspectionTemplate.objects.prefetch_related("items")

    @extend_schema(
        tags=[TAG],
        summary="Criar checklist",
        description="Permissão: inspection_templates.manage (Administrador).",
        request=TemplateWriteSerializer,
        responses={201: InspectionTemplateSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = TemplateWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        template = services.create_template(request=request, **data.validated_data)
        return Response(InspectionTemplateSerializer(template).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar checklist",
        description=(
            "Permissão: inspection_templates.manage. Alterar `items` de uma checklist já usada "
            "dá 409 TEMPLATE_IN_USE (crie uma nova)."
        ),
        request=TemplateWriteSerializer(partial=True),
        responses={200: InspectionTemplateSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        template = self.get_object()
        data = TemplateWriteSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        services.update_template(template=template, request=request, **data.validated_data)
        template = self.get_queryset().get(pk=template.pk)
        return Response(InspectionTemplateSerializer(template).data)
