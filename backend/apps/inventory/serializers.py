from decimal import Decimal

from rest_framework import serializers

from apps.core.fields import BulkListSerializer, BulkRelatedField, RelatedField

from .models import (
    Part,
    PartCategory,
    StockCount,
    StockCountLine,
    StockMovement,
    Tool,
    ToolCondition,
    Unit,
)

POSITIVE = Decimal("0.001")


class InvPartRef(serializers.Serializer):
    id = serializers.UUIDField()
    sku = serializers.CharField()
    name = serializers.CharField()
    unit = serializers.CharField()


class PartCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = PartCategory
        fields = ["id", "name"]


class InvCategoryWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)


class HidesCostMixin:
    """Remove os campos de custo salvo se o contexto trouxer ``show_cost=True``.

    Por omissão esconde: um serializer usado sem contexto nunca expõe custos.
    """

    cost_fields: tuple[str, ...] = ()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get("show_cost"):
            for field in self.cost_fields:
                data.pop(field, None)
        return data


class PartSerializer(HidesCostMixin, serializers.ModelSerializer):
    cost_fields = ("average_cost",)
    category = PartCategorySerializer(read_only=True, allow_null=True)
    unit_label = serializers.CharField(source="get_unit_display", read_only=True)
    low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Part
        fields = [
            "id",
            "category",
            "sku",
            "manufacturer_ref",
            "name",
            "brand",
            "unit",
            "unit_label",
            "quantity",
            "average_cost",
            "sale_price",
            "min_stock",
            "low_stock",
            "location",
            "is_active",
        ]


class PartWriteSerializer(serializers.Serializer):
    category = RelatedField(queryset=PartCategory.objects.all(), required=False, allow_null=True)
    sku = serializers.CharField(max_length=40)
    manufacturer_ref = serializers.CharField(max_length=60, required=False, allow_blank=True)
    name = serializers.CharField(max_length=150)
    brand = serializers.CharField(max_length=60, required=False, allow_blank=True)
    unit = serializers.ChoiceField(choices=Unit.choices, required=False)
    sale_price = serializers.DecimalField(
        max_digits=16, decimal_places=2, min_value=Decimal(0), required=False
    )
    min_stock = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal(0), required=False
    )
    location = serializers.CharField(max_length=60, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class ReceiveSerializer(serializers.Serializer):
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=POSITIVE)
    unit_cost = serializers.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal(0))
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class AdjustSerializer(serializers.Serializer):
    delta = serializers.DecimalField(max_digits=12, decimal_places=3)
    reason = serializers.CharField(max_length=255)


class MovementSerializer(HidesCostMixin, serializers.ModelSerializer):
    cost_fields = ("unit_cost",)
    part = InvPartRef(read_only=True)
    movement_type_label = serializers.CharField(source="get_movement_type_display")
    reference_type_label = serializers.CharField(source="get_reference_type_display")
    signed_quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    created_by = serializers.CharField(source="created_by.full_name", default=None)
    is_reversed = serializers.SerializerMethodField()

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "part",
            "movement_type",
            "movement_type_label",
            "quantity",
            "signed_quantity",
            "unit_cost",
            "balance_after",
            "reference_type",
            "reference_type_label",
            "reference_id",
            "reason",
            "created_by",
            "created_at",
            "is_reversed",
        ]

    def get_is_reversed(self, obj) -> bool:
        return hasattr(obj, "reversal")


class InvReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class CountLineSerializer(serializers.ModelSerializer):
    part = InvPartRef(read_only=True)
    difference = serializers.SerializerMethodField()

    class Meta:
        model = StockCountLine
        fields = ["part", "expected_quantity", "counted_quantity", "difference"]

    def get_difference(self, obj) -> str | None:
        if obj.counted_quantity is None:
            return None
        return str(obj.counted_quantity - obj.expected_quantity)


class StockCountSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = StockCount
        fields = ["id", "status", "status_label", "notes", "closed_at", "created_at"]


class StockCountDetailSerializer(StockCountSerializer):
    lines = CountLineSerializer(many=True, read_only=True)

    class Meta(StockCountSerializer.Meta):
        fields = [*StockCountSerializer.Meta.fields, "lines"]


class CountOpenSerializer(serializers.Serializer):
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class CountValueSerializer(serializers.Serializer):
    # Peças resolvidas em bloco (uma consulta para todas as linhas).
    part = BulkRelatedField(queryset=Part.objects.all())
    counted_quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal(0), allow_null=True
    )

    class Meta:
        list_serializer_class = BulkListSerializer


class CountRecordSerializer(serializers.Serializer):
    lines = CountValueSerializer(many=True)


class ToolSerializer(serializers.ModelSerializer):
    condition_label = serializers.CharField(source="get_condition_display", read_only=True)

    class Meta:
        model = Tool
        fields = [
            "id",
            "code",
            "name",
            "condition",
            "condition_label",
            "location",
            "notes",
        ]


class ToolWriteSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=30)
    name = serializers.CharField(max_length=150)
    condition = serializers.ChoiceField(choices=ToolCondition.choices, required=False)
    location = serializers.CharField(max_length=80, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
