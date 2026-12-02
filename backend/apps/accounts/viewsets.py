
from django.db.models import Model, QuerySet
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.tenants.models import Tenant

from .models import Membership
from .permissions import RolePermission, tenant_required_error


class TenantScopedViewSet(viewsets.GenericViewSet):
    """ViewSet com isolamento obrigatório por empresa.

    Subclasses:
    - implementam `scoped_queryset(tenant, membership)` (normalmente um selector);
    - declaram `permission_map` (acção → código RBAC);
    - fazem as escritas através de services, usando `self.tenant`.

    Garantias:
    - o queryset é SEMPRE filtrado pela empresa activa, mesmo que o selector o
      esqueça (filtro aplicado aqui por cima);
    - objectos de outra empresa respondem 404 (não 403: não revelam existência);
    - sem empresa activa → 403 TENANT_REQUIRED.
    """

    permission_classes = [IsAuthenticated, RolePermission]
    permission_map: dict[str, str] = {}
    tenant_field = "tenant"

    @property
    def tenant(self) -> Tenant:
        tenant = getattr(self.request, "tenant", None)
        if tenant is None:
            raise tenant_required_error()
        return tenant

    @property
    def membership(self) -> Membership:
        membership = getattr(self.request, "membership", None)
        if membership is None:
            raise tenant_required_error()
        return membership

    def scoped_queryset(self, tenant: Tenant, membership: Membership) -> QuerySet[Model]:
        raise NotImplementedError(f"{type(self).__name__} tem de implementar scoped_queryset().")

    def initial(self, request, *args, **kwargs) -> None:
        super().initial(request, *args, **kwargs)
        # Rotas de detalhe: o objecto é resolvido ANTES do handler. Um objecto de
        # outra empresa responde sempre 404, mesmo que o corpo do pedido seja
        # inválido (validar primeiro devolveria 400 e revelaria que existe).
        if (self.lookup_url_kwarg or self.lookup_field) in self.kwargs:
            self.get_object()

    def get_object(self) -> Model:
        # Cache por pedido: `initial` e o handler partilham a mesma consulta.
        if not hasattr(self, "_scoped_object"):
            self._scoped_object = super().get_object()
        return self._scoped_object

    def get_queryset(self) -> QuerySet[Model]:
        if getattr(self, "swagger_fake_view", False):
            # Geração do schema OpenAPI: não há pedido real nem empresa activa.
            return self.serializer_class.Meta.model.objects.none()
        tenant = self.tenant
        queryset = self.scoped_queryset(tenant, self.membership)
        return queryset.filter(**{self.tenant_field: tenant})
