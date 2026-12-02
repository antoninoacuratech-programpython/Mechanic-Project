from rest_framework import serializers

from .health import COMPONENT_STATUSES


class LivenessSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok"])


class ReadinessSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok", "unavailable"])
    components = serializers.DictField(
        child=serializers.ChoiceField(choices=COMPONENT_STATUSES),
        help_text=(
            "Estado de cada dependência: database, redis. 'not_configured' indica uma "
            "dependência opcional ausente (Redis em desenvolvimento local) e não torna "
            "o sistema indisponível."
        ),
    )
