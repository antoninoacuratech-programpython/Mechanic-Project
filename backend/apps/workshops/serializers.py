from rest_framework import serializers

from .models import Workshop, workshop_code_validator

_FIELDS = [
    "name",
    "code",
    "address",
    "province",
    "municipality",
    "phone",
    "email",
    "is_headquarters",
]


class WorkshopSerializer(serializers.ModelSerializer):
    """Leitura. Nunca expõe `tenant` (06_SECURITY.md §7)."""

    class Meta:
        model = Workshop
        fields = ["id", *_FIELDS, "is_active", "created_at", "updated_at"]
        read_only_fields = fields


class WorkshopWriteSerializer(serializers.Serializer):
    """Criação e edição. Campos desconhecidos (ex.: `tenant`) são ignorados."""

    name = serializers.CharField(max_length=150)
    code = serializers.CharField(max_length=10)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    province = serializers.CharField(max_length=60, required=False, allow_blank=True)
    municipality = serializers.CharField(max_length=60, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    is_headquarters = serializers.BooleanField(required=False)

    def validate_code(self, value: str) -> str:
        value = value.strip().upper()
        workshop_code_validator(value)
        return value
