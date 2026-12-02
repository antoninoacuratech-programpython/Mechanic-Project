from rest_framework import serializers

from apps.core.models import Oficina


class OficinaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Oficina
        fields = [
            "name",
            "legal_name",
            "nif",
            "email",
            "phone",
            "address",
            "city",
            "province",
            "currency",
            "timezone",
            "default_vat_rate",
            "allow_negative_stock",
            "quote_validity_days",
            "updated_at",
        ]
        read_only_fields = ["currency", "updated_at"]


class StatSerializer(serializers.Serializer):
    key = serializers.CharField(help_text="Identificador estável do indicador.")
    label = serializers.CharField()
    value = serializers.DecimalField(max_digits=14, decimal_places=2, coerce_to_string=False)
    kind = serializers.ChoiceField(choices=["count", "money"])
    tone = serializers.ChoiceField(
        choices=["success", "danger", "info", "warning", "neutral"],
        help_text="Cor sugerida para o cartão.",
    )
    hint = serializers.CharField(required=False, allow_blank=True)


class PanelSerializer(serializers.Serializer):
    panel = serializers.ChoiceField(choices=["admin", "reception", "mechanic"])
    title = serializers.CharField()
    stats = StatSerializer(many=True)
