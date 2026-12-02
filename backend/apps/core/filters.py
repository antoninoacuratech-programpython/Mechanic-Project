"""Filtros DRF com valores por omissão seguros."""

from rest_framework.filters import OrderingFilter


class SafeOrderingFilter(OrderingFilter):
    """`?ordering=` só sobre campos que a view declara em `ordering_fields`.

    O OrderingFilter do DRF, sem `ordering_fields`, aceita qualquer campo legível
    do serializer — incluindo campos que o serializer esconde a certos perfis em
    `to_representation` (ex.: custo/hora do mecânico). Ordenar por eles revela a
    ordem dos valores. Aqui, sem declaração explícita, o cliente não escolhe a
    ordenação e vale a `ordering` da view.
    """

    def get_valid_fields(self, queryset, view, context=None):
        if getattr(view, "ordering_fields", None) is None:
            return []
        if view.ordering_fields == "__all__":  # proibido: obriga a listar os campos
            return []
        return super().get_valid_fields(queryset, view, context or {})
