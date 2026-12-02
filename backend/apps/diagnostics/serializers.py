from rest_framework import serializers

from apps.appointments.models import Appointment
from apps.core.fields import TenantScopedRelatedField
from apps.customers.models import Customer
from apps.mechanics.models import Mechanic
from apps.vehicles.models import Vehicle
from apps.workshops.models import Workshop

from .models import (
    Condition,
    Diagnostic,
    DiagnosticFinding,
    DiagnosticPhoto,
    InspectionItem,
    InspectionResult,
    InspectionTemplate,
    Severity,
)


class _Ref(serializers.Serializer):
    id = serializers.UUIDField()


class DiagnosticWorkshopRef(_Ref):
    name = serializers.CharField()


class DiagnosticCustomerRef(_Ref):
    name = serializers.CharField()
    phone = serializers.CharField()


class DiagnosticVehicleRef(_Ref):
    plate = serializers.CharField()
    make = serializers.CharField()
    model = serializers.CharField()


class DiagnosticMechanicRef(_Ref):
    full_name = serializers.CharField()


# --- Checklists ---------------------------------------------------------------------


class InspectionItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InspectionItem
        fields = ["id", "group", "label", "position"]


class InspectionTemplateSerializer(serializers.ModelSerializer):
    items = InspectionItemSerializer(many=True, read_only=True)

    class Meta:
        model = InspectionTemplate
        fields = ["id", "name", "is_active", "items"]


class TemplateItemWriteSerializer(serializers.Serializer):
    group = serializers.CharField(max_length=80)
    label = serializers.CharField(max_length=160)


class TemplateWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    is_active = serializers.BooleanField(required=False)
    items = TemplateItemWriteSerializer(many=True)


# --- Diagnósticos -------------------------------------------------------------------


class FindingSerializer(serializers.ModelSerializer):
    severity_label = serializers.CharField(source="get_severity_display", read_only=True)

    class Meta:
        model = DiagnosticFinding
        fields = ["description", "severity", "severity_label", "is_future_recommendation"]


class ResultSerializer(serializers.ModelSerializer):
    item = serializers.UUIDField(source="item_id")

    class Meta:
        model = InspectionResult
        fields = ["item", "condition", "note"]


class PhotoSerializer(serializers.ModelSerializer):
    content_type = serializers.CharField(source="file.content_type")
    size = serializers.IntegerField(source="file.size")

    class Meta:
        model = DiagnosticPhoto
        fields = ["id", "diagnostic", "caption", "content_type", "size", "created_at"]


class DiagnosticSerializer(serializers.ModelSerializer):
    workshop = DiagnosticWorkshopRef(read_only=True)
    customer = DiagnosticCustomerRef(read_only=True)
    vehicle = DiagnosticVehicleRef(read_only=True)
    performed_by = DiagnosticMechanicRef(read_only=True, allow_null=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Diagnostic
        fields = [
            "id",
            "workshop",
            "customer",
            "vehicle",
            "appointment",
            "performed_by",
            "mileage_in",
            "customer_complaint",
            "status",
            "status_label",
            "completed_at",
            "created_at",
            "updated_at",
        ]


class DiagnosticDetailSerializer(DiagnosticSerializer):
    template = InspectionTemplateSerializer(read_only=True)
    symptoms = serializers.SerializerMethodField()
    findings = FindingSerializer(many=True, read_only=True)
    results = ResultSerializer(many=True, read_only=True)
    photos = PhotoSerializer(many=True, read_only=True)

    class Meta(DiagnosticSerializer.Meta):
        fields = [
            *DiagnosticSerializer.Meta.fields,
            "technical_diagnosis",
            "recommendations",
            "template",
            "symptoms",
            "findings",
            "results",
            "photos",
        ]

    def get_symptoms(self, obj) -> list[str]:
        return [s.description for s in obj.symptoms.all()]


class DiagnosticCreateSerializer(serializers.Serializer):
    """Com `appointment`, oficina/cliente/veículo/técnico vêm do agendamento."""

    appointment = TenantScopedRelatedField(
        queryset=Appointment.objects.all(), required=False, allow_null=True
    )
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all(), required=False)
    customer = TenantScopedRelatedField(queryset=Customer.objects.all(), required=False)
    vehicle = TenantScopedRelatedField(queryset=Vehicle.objects.all(), required=False)
    performed_by = TenantScopedRelatedField(
        queryset=Mechanic.objects.all(), required=False, allow_null=True
    )
    template = TenantScopedRelatedField(
        queryset=InspectionTemplate.objects.filter(is_active=True), required=False, allow_null=True
    )
    mileage_in = serializers.IntegerField(min_value=0, max_value=5_000_000)
    mileage_override_reason = serializers.CharField(
        max_length=255, required=False, allow_blank=True
    )
    customer_complaint = serializers.CharField()
    symptoms = serializers.ListField(
        child=serializers.CharField(max_length=200), required=False, max_length=50
    )


class FindingWriteSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=300)
    severity = serializers.ChoiceField(choices=Severity.choices)
    is_future_recommendation = serializers.BooleanField(required=False, default=False)


class ResultWriteSerializer(serializers.Serializer):
    item = TenantScopedRelatedField(queryset=InspectionItem.objects.all())
    condition = serializers.ChoiceField(choices=Condition.choices)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class DiagnosticUpdateSerializer(serializers.Serializer):
    """Listas (`symptoms`, `findings`, `results`), se enviadas, substituem as existentes."""

    customer_complaint = serializers.CharField(required=False)
    technical_diagnosis = serializers.CharField(required=False, allow_blank=True)
    recommendations = serializers.CharField(required=False, allow_blank=True)
    performed_by = TenantScopedRelatedField(
        queryset=Mechanic.objects.all(), required=False, allow_null=True
    )
    symptoms = serializers.ListField(
        child=serializers.CharField(max_length=200), required=False, max_length=50
    )
    findings = FindingWriteSerializer(many=True, required=False)
    results = ResultWriteSerializer(many=True, required=False)


class PhotoUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    caption = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
