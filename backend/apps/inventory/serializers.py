from decimal import Decimal

from rest_framework import serializers

from apps.core.fields import TenantScopedRelatedField
from apps.workshops.models import Workshop

from .models import (
    Part,
    PartCategory,
    StockCount,
    StockCountLine,
    StockLevel,
    StockMovement,
    Tool,
    ToolCondition,
    Unit,
)

POSITIVE = Decimal("0.001")


class InvWorkshopRef(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    code = serializers.CharField()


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


class LevelSerializer(serializers.ModelSerializer):
    workshop = InvWorkshopRef(read_only=True)
    part = InvPartRef(read_only=True)
    effective_min = serializers.DecimalField(
        max_digits=12, decimal_places=3, read_only=True, allow_null=True, default=None
    )

    class Meta:
        model = StockLevel
        fields = ["id", "part", "workshop", "quantity", "min_stock", "effective_min", "location"]


class PartSerializer(serializers.ModelSerializer):
    category = PartCategorySerializer(read_only=True, allow_null=True)
    unit_label = serializers.CharField(source="get_unit_display", read_only=True)
    total_quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, read_only=True, default=None
    )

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
            "average_cost",
            "sale_price",
            "min_stock",
            "is_active",
            "total_quantity",
        ]


class PartDetailSerializer(PartSerializer):
    levels = serializers.SerializerMethodField()

    class Meta(PartSerializer.Meta):
        fields = [*PartSerializer.Meta.fields, "levels"]

    def get_levels(self, obj) -> list[dict]:
        levels = self.context.get("levels", [])
        return LevelSerializer(levels, many=True).data


class PartWriteSerializer(serializers.Serializer):
    category = TenantScopedRelatedField(
        queryset=PartCategory.objects.all(), required=False, allow_null=True
    )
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
    is_active = serializers.BooleanField(required=False)


class ReceiveSerializer(serializers.Serializer):
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all())
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=POSITIVE)
    unit_cost = serializers.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal(0))
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class AdjustSerializer(serializers.Serializer):
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all())
    delta = serializers.DecimalField(max_digits=12, decimal_places=3)
    reason = serializers.CharField(max_length=255)


class InvTransferSerializer(serializers.Serializer):
    source = TenantScopedRelatedField(queryset=Workshop.objects.all())
    target = TenantScopedRelatedField(queryset=Workshop.objects.all())
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=POSITIVE)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class LevelSettingsSerializer(serializers.Serializer):
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all())
    min_stock = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal(0), required=False, allow_null=True
    )
    location = serializers.CharField(max_length=60, required=False, allow_blank=True)


class MovementSerializer(serializers.ModelSerializer):
    workshop = InvWorkshopRef(read_only=True)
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
            "workshop",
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
            "transfer_group_id",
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
    workshop = InvWorkshopRef(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = StockCount
        fields = ["id", "workshop", "status", "status_label", "notes", "closed_at", "created_at"]


class StockCountDetailSerializer(StockCountSerializer):
    lines = CountLineSerializer(many=True, read_only=True)

    class Meta(StockCountSerializer.Meta):
        fields = [*StockCountSerializer.Meta.fields, "lines"]


class CountOpenSerializer(serializers.Serializer):
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all())
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class CountValueSerializer(serializers.Serializer):
    part = TenantScopedRelatedField(queryset=Part.objects.all())
    counted_quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal(0), allow_null=True
    )


class CountRecordSerializer(serializers.Serializer):
    lines = CountValueSerializer(many=True)


class ToolSerializer(serializers.ModelSerializer):
    workshop = InvWorkshopRef(read_only=True)
    condition_label = serializers.CharField(source="get_condition_display", read_only=True)

    class Meta:
        model = Tool
        fields = [
            "id",
            "workshop",
            "code",
            "name",
            "condition",
            "condition_label",
            "location",
            "notes",
        ]


class ToolWriteSerializer(serializers.Serializer):
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all())
    code = serializers.CharField(max_length=30)
    name = serializers.CharField(max_length=150)
    condition = serializers.ChoiceField(choices=ToolCondition.choices, required=False)
    location = serializers.CharField(max_length=80, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
