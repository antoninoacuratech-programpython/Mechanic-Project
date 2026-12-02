from rest_framework import serializers

from apps.core.fields import TenantScopedRelatedField
from apps.customers.models import Customer
from apps.mechanics.models import Mechanic
from apps.vehicles.models import Vehicle
from apps.workshops.models import Workshop

from .models import TRANSITIONS, Appointment, AppointmentStatus


class _Ref(serializers.Serializer):
    id = serializers.UUIDField()


class AppointmentWorkshopRef(_Ref):
    name = serializers.CharField()


class AppointmentCustomerRef(_Ref):
    name = serializers.CharField()
    phone = serializers.CharField()


class AppointmentVehicleRef(_Ref):
    plate = serializers.CharField()
    make = serializers.CharField()
    model = serializers.CharField()


class AppointmentMechanicRef(_Ref):
    full_name = serializers.CharField()


class AppointmentSerializer(serializers.ModelSerializer):
    workshop = AppointmentWorkshopRef(read_only=True)
    customer = AppointmentCustomerRef(read_only=True)
    vehicle = AppointmentVehicleRef(read_only=True)
    assigned_mechanic = AppointmentMechanicRef(read_only=True, allow_null=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    allowed_transitions = serializers.SerializerMethodField()
    # Diagnóstico aberto a partir deste agendamento (relação inversa; sem importar
    # `diagnostics`, que está numa camada acima).
    diagnostic_id = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "id",
            "workshop",
            "customer",
            "vehicle",
            "service",
            "assigned_mechanic",
            "start_at",
            "end_at",
            "status",
            "status_label",
            "allowed_transitions",
            "diagnostic_id",
            "notes",
            "cancel_reason",
            "created_at",
            "updated_at",
        ]

    def get_diagnostic_id(self, obj) -> str | None:
        diagnostic = getattr(obj, "diagnostic", None)
        return str(diagnostic.pk) if diagnostic is not None else None

    def get_allowed_transitions(self, obj) -> list[str]:
        return sorted(TRANSITIONS[obj.status])


class AppointmentWriteSerializer(serializers.Serializer):
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all())
    customer = TenantScopedRelatedField(queryset=Customer.objects.all())
    vehicle = TenantScopedRelatedField(queryset=Vehicle.objects.all())
    service = serializers.CharField(max_length=200)
    assigned_mechanic = TenantScopedRelatedField(
        queryset=Mechanic.objects.all(), required=False, allow_null=True
    )
    start_at = serializers.DateTimeField()
    end_at = serializers.DateTimeField()
    notes = serializers.CharField(required=False, allow_blank=True)
    confirm_conflicts = serializers.BooleanField(required=False, default=False)


class TransitionSerializer(serializers.Serializer):
    to = serializers.ChoiceField(choices=AppointmentStatus.choices)
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
