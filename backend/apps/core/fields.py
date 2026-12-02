"""Campos de serializer partilhados."""

import uuid

from rest_framework import serializers


class RelatedField(serializers.PrimaryKeyRelatedField):
    """Relação por UUID com mensagens de erro em português."""

    default_error_messages = {
        "does_not_exist": "Registo não encontrado.",
        "incorrect_type": "Identificador inválido.",
    }


# --- Validação em bloco de relações em listas (evita um SELECT por linha) -------------
#
# Uso: o serializer da linha declara as relações com `BulkRelatedField` e
# `Meta.list_serializer_class = BulkListSerializer`. Ao validar uma lista, o
# `BulkListSerializer` resolve todos os identificadores de cada campo numa só
# consulta (`in_bulk`) e cada campo lê dessa cache: N linhas → 1 consulta por campo.
# Identificadores inválidos ou inexistentes caem no caminho normal do `RelatedField`,
# por isso os erros (campo e mensagem) são exactamente os mesmos.


def _key(value) -> str | None:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, str):
        try:
            return str(uuid.UUID(value))
        except ValueError:
            return None
    return None


class BulkRelatedField(RelatedField):
    """`RelatedField` que usa a cache preenchida pelo `BulkListSerializer` pai."""

    _bulk_cache: dict | None = None

    def to_internal_value(self, data):
        if self._bulk_cache is not None and not isinstance(data, bool):
            key = _key(data)
            if key is not None and key in self._bulk_cache:
                return self._bulk_cache[key]
        return super().to_internal_value(data)


class BulkListSerializer(serializers.ListSerializer):
    def to_internal_value(self, data):
        if isinstance(data, list):
            for name, field in self.child.fields.items():
                if not isinstance(field, BulkRelatedField) or field.read_only:
                    continue
                keys = {
                    key
                    for row in data
                    if isinstance(row, dict)
                    for key in [_key(row.get(name))]
                    if key is not None
                }
                # A queryset do campo mantém os filtros (ex.: só peças activas).
                found = field.get_queryset().in_bulk(list(keys)) if keys else {}
                field._bulk_cache = {str(pk): obj for pk, obj in found.items()}
        return super().to_internal_value(data)
