"""Campos de serializer com isolamento multi-tenant (06_SECURITY.md, T5)."""

from rest_framework import serializers


class TenantScopedRelatedField(serializers.PrimaryKeyRelatedField):
    """Relação por UUID restrita à empresa activa do pedido.

    Impede que um utilizador da empresa A associe um registo seu a um objecto
    da empresa B enviando o UUID desse objecto: fora da empresa activa, o
    objecto simplesmente "não existe" (erro de validação genérico).

    Requer `request` no contexto do serializer, com `request.tenant` definido
    pela autenticação. Sem empresa activa, nenhum objecto é aceite.
    """

    default_error_messages = {
        "does_not_exist": "Registo não encontrado.",
        "incorrect_type": "Identificador inválido.",
    }

    def __init__(self, *, tenant_field: str = "tenant", **kwargs):
        self.tenant_field = tenant_field
        super().__init__(**kwargs)

    def get_queryset(self):
        queryset = super().get_queryset()
        request = self.context.get("request")
        tenant = getattr(request, "tenant", None)
        if tenant is None:
            return queryset.none()
        return queryset.filter(**{self.tenant_field: tenant})
