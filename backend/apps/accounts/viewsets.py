from django.db.models import Model, QuerySet
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import User
from .permissions import RolePermission


class ScopedViewSet(viewsets.GenericViewSet):
    """ViewSet base com autorização por perfil.

    Subclasses:
    - implementam `scoped_queryset(user)` (normalmente um selector, que pode
      restringir o que o Mecânico vê ao seu próprio trabalho);
    - declaram `permission_map` (acção → código RBAC);
    - fazem as escritas através de services.

    Objectos fora do queryset do utilizador respondem 404 (não revelam existência).
    """

    permission_classes = [IsAuthenticated, RolePermission]
    permission_map: dict[str, str] = {}

    @property
    def user(self) -> User:
        return self.request.user

    def scoped_queryset(self, user: User) -> QuerySet[Model]:
        raise NotImplementedError(f"{type(self).__name__} tem de implementar scoped_queryset().")

    def initial(self, request, *args, **kwargs) -> None:
        super().initial(request, *args, **kwargs)
        # Rotas de detalhe: o objecto é resolvido ANTES do handler, para que um
        # objecto inacessível responda sempre 404, mesmo com corpo inválido.
        if (self.lookup_url_kwarg or self.lookup_field) in self.kwargs:
            self.get_object()

    def get_object(self) -> Model:
        # Cache por pedido: `initial` e o handler partilham a mesma consulta.
        if not hasattr(self, "_scoped_object"):
            self._scoped_object = super().get_object()
        return self._scoped_object

    def get_queryset(self) -> QuerySet[Model]:
        if getattr(self, "swagger_fake_view", False):
            # Geração do schema OpenAPI: não há pedido real.
            return self.serializer_class.Meta.model.objects.none()
        return self.scoped_queryset(self.user)
