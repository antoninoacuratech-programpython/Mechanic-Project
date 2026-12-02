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

from . import selectors, services
from .models import Customer, CustomerContact
from .serializers import (
    ContactUpdateSerializer,
    ContactWriteSerializer,
    CustomerContactSerializer,
    CustomerDetailSerializer,
    CustomerSerializer,
    CustomerWriteSerializer,
)

TAG = "Clientes"
_VIEW = "Permissão: customers.view (toda a equipa)."
_MANAGE = "Permissão: customers.manage (Proprietário, Administrador, Gerente, Recepcionista)."
_ERRORS = {
    403: OpenApiResponse(description="PERMISSION_DENIED | TENANT_REQUIRED"),
    404: OpenApiResponse(description="NOT_FOUND (inclui clientes de outras empresas)"),
}


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar clientes",
        description=(
            f"{_VIEW} `search`: nome, NIF, e-mail, telefone ou matrícula. `is_active`: true/false."
        ),
        parameters=[OpenApiParameter("is_active", bool, required=False)],
    ),
    retrieve=extend_schema(
        tags=[TAG],
        summary="Detalhe de cliente (com contactos)",
        description=_VIEW,
        responses={200: CustomerDetailSerializer, **_ERRORS},
    ),
)
class CustomerViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = CustomerSerializer
    # Sem search_fields: o SearchFilter genérico não actua; a pesquisa (com
    # normalização de telefone, NIF e matrícula) é feita em scoped_queryset.
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]
    permission_map = {
        "list": "customers.view",
        "retrieve": "customers.view",
        "create": "customers.manage",
        "partial_update": "customers.manage",
        "deactivate": "customers.deactivate",
        "activate": "customers.deactivate",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = selectors.customers_for_tenant(tenant)
        if self.action == "retrieve":
            queryset = queryset.prefetch_related("contacts")
        term = self.request.query_params.get("search", "")
        if term:
            # Subconsulta: a pesquisa por matrícula faz join com veículos sem duplicar linhas.
            matching = Customer.objects.filter(tenant=tenant).filter(selectors.search_filter(term))
            queryset = queryset.filter(id__in=matching.values("id"))
        active = self.request.query_params.get("is_active")
        if active in ("true", "false"):
            queryset = queryset.filter(is_active=active == "true")
        return queryset

    def get_serializer_class(self):
        return CustomerDetailSerializer if self.action == "retrieve" else CustomerSerializer

    @extend_schema(
        tags=[TAG],
        summary="Registar cliente",
        description=(
            f"{_MANAGE} 409 CUSTOMER_NIF_EXISTS (NIF repetido). 409 POSSIBLE_DUPLICATE_CUSTOMER "
            "quando o telefone já existe: reenviar com `confirm_duplicate: true` para gravar."
        ),
        request=CustomerWriteSerializer,
        responses={201: CustomerSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = CustomerWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        customer = services.create_customer(
            tenant=self.tenant, actor=request.user, request=request, **data.validated_data
        )
        return Response(CustomerSerializer(customer).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar cliente",
        description=_MANAGE,
        request=CustomerWriteSerializer(partial=True),
        responses={200: CustomerSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        data = CustomerWriteSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        customer = services.update_customer(
            customer=self.get_object(), request=request, **data.validated_data
        )
        return Response(CustomerSerializer(customer).data)

    @extend_schema(
        tags=[TAG],
        summary="Desactivar cliente",
        description="Permissão: customers.deactivate (Proprietário, Administrador, Gerente).",
        request=None,
        responses={200: CustomerSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk=None) -> Response:
        customer = services.set_customer_active(
            customer=self.get_object(), active=False, request=request
        )
        return Response(CustomerSerializer(customer).data)

    @extend_schema(
        tags=[TAG],
        summary="Reactivar cliente",
        description="Permissão: customers.deactivate.",
        request=None,
        responses={200: CustomerSerializer, **_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def activate(self, request: Request, pk=None) -> Response:
        customer = services.set_customer_active(
            customer=self.get_object(), active=True, request=request
        )
        return Response(CustomerSerializer(customer).data)


@extend_schema_view(
    list=extend_schema(
        tags=[TAG],
        summary="Listar contactos",
        description=f"{_VIEW} Filtrar com `customer=<uuid>`.",
        parameters=[OpenApiParameter("customer", str, required=False)],
    ),
    retrieve=extend_schema(tags=[TAG], summary="Detalhe de contacto", description=_VIEW),
)
class CustomerContactViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, TenantScopedViewSet):
    serializer_class = CustomerContactSerializer
    permission_map = {
        "list": "customers.view",
        "retrieve": "customers.view",
        "create": "customers.manage",
        "partial_update": "customers.manage",
        "destroy": "customers.manage",
    }

    def scoped_queryset(self, tenant, membership):
        queryset = CustomerContact.objects.filter(tenant=tenant)
        customer = self.request.query_params.get("customer")
        if customer:
            queryset = queryset.filter(customer_id=customer)
        return queryset

    @extend_schema(
        tags=[TAG],
        summary="Adicionar contacto",
        description=(
            f"{_MANAGE} `customer` tem de ser um cliente da empresa activa (400 caso contrário)."
        ),
        request=ContactWriteSerializer,
        responses={201: CustomerContactSerializer, **_ERRORS},
    )
    def create(self, request: Request) -> Response:
        data = ContactWriteSerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        contact = services.add_contact(customer=values.pop("customer"), request=request, **values)
        return Response(CustomerContactSerializer(contact).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=[TAG],
        summary="Editar contacto",
        description=_MANAGE,
        request=ContactUpdateSerializer,
        responses={200: CustomerContactSerializer, **_ERRORS},
    )
    def partial_update(self, request: Request, pk=None) -> Response:
        data = ContactUpdateSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        contact = services.update_contact(
            contact=self.get_object(), request=request, **data.validated_data
        )
        return Response(CustomerContactSerializer(contact).data)

    @extend_schema(
        tags=[TAG],
        summary="Remover contacto",
        description=_MANAGE,
        responses={204: None, **_ERRORS},
    )
    def destroy(self, request: Request, pk=None) -> Response:
        services.remove_contact(contact=self.get_object(), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)
