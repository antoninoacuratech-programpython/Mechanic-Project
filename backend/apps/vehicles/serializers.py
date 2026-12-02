from rest_framework import serializers

from apps.core.fields import TenantScopedRelatedField
from apps.customers.models import Customer

from .models import FuelType, MileageReading, Vehicle, VehicleOwnership


class CustomerRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name", "phone"]
        read_only_fields = fields


class VehicleSerializer(serializers.ModelSerializer):
    customer = CustomerRefSerializer(read_only=True)
    fuel_type_label = serializers.CharField(source="get_fuel_type_display", read_only=True)

    class Meta:
        model = Vehicle
        fields = [
            "id",
            "customer",
            "plate",
            "make",
            "model",
            "year",
            "color",
            "vin",
            "fuel_type",
            "fuel_type_label",
            "current_mileage",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class OwnershipSerializer(serializers.ModelSerializer):
    customer = CustomerRefSerializer(read_only=True)

    class Meta:
        model = VehicleOwnership
        fields = ["id", "customer", "start_date", "end_date"]
        read_only_fields = fields


class MileageReadingSerializer(serializers.ModelSerializer):
    source_label = serializers.CharField(source="get_source_display", read_only=True)
    recorded_by = serializers.EmailField(source="recorded_by.email", read_only=True, default=None)

    class Meta:
        model = MileageReading
        fields = [
            "id",
            "value",
            "source",
            "source_label",
            "override_reason",
            "recorded_by",
            "created_at",
        ]
        read_only_fields = fields


class VehicleDetailSerializer(VehicleSerializer):
    ownerships = OwnershipSerializer(many=True, read_only=True)

    class Meta(VehicleSerializer.Meta):
        fields = [*VehicleSerializer.Meta.fields, "ownerships"]
        read_only_fields = fields


class VehicleWriteSerializer(serializers.Serializer):
    customer = TenantScopedRelatedField(queryset=Customer.objects.all())
    plate = serializers.CharField(max_length=20)
    make = serializers.CharField(max_length=60)
    model = serializers.CharField(max_length=60, required=False, allow_blank=True)
    year = serializers.IntegerField(required=False, allow_null=True)
    color = serializers.CharField(max_length=40, required=False, allow_blank=True)
    vin = serializers.CharField(max_length=30, required=False, allow_blank=True)
    fuel_type = serializers.ChoiceField(choices=FuelType.choices, required=False, allow_blank=True)
    current_mileage = serializers.IntegerField(min_value=0, required=False)
    notes = serializers.CharField(required=False, allow_blank=True)


class VehicleUpdateSerializer(serializers.Serializer):
    """Edição: o proprietário muda por transferência e a quilometragem por leitura."""

    plate = serializers.CharField(max_length=20, required=False)
    make = serializers.CharField(max_length=60, required=False)
    model = serializers.CharField(max_length=60, required=False, allow_blank=True)
    year = serializers.IntegerField(required=False, allow_null=True)
    color = serializers.CharField(max_length=40, required=False, allow_blank=True)
    vin = serializers.CharField(max_length=30, required=False, allow_blank=True)
    fuel_type = serializers.ChoiceField(choices=FuelType.choices, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class TransferSerializer(serializers.Serializer):
    customer = TenantScopedRelatedField(queryset=Customer.objects.all())


class MileageWriteSerializer(serializers.Serializer):
    value = serializers.IntegerField(min_value=0, max_value=5_000_000)
    override_reason = serializers.CharField(max_length=255, required=False, allow_blank=True)
