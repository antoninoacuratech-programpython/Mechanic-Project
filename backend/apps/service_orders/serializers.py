from decimal import Decimal

from rest_framework import serializers

from apps.core.fields import TenantScopedRelatedField
from apps.customers.models import Customer
from apps.diagnostics.models import Diagnostic
from apps.inventory.models import Part
from apps.mechanics.models import Mechanic
from apps.vehicles.models import Vehicle
from apps.workshops.models import Workshop

from . import services
from .models import (
    DecisionChannel,
    ItemType,
    OrderStatus,
    Priority,
    Quote,
    ServiceCatalogItem,
    ServiceCategory,
    ServiceOrder,
    ServiceOrderStatusHistory,
    ServiceOrderTask,
)


class _Ref(serializers.Serializer):
    id = serializers.UUIDField()


class SoWorkshopRef(_Ref):
    name = serializers.CharField()
    code = serializers.CharField()


class SoCustomerRef(_Ref):
    name = serializers.CharField()
    phone = serializers.CharField()
    nif = serializers.CharField()


class SoVehicleRef(_Ref):
    plate = serializers.CharField()
    make = serializers.CharField()
    model = serializers.CharField()


class SoMechanicRef(_Ref):
    full_name = serializers.CharField()
    # Para o cliente saber se a tarefa é do utilizador autenticado (o backend valida).
    user_id = serializers.UUIDField(allow_null=True)


# --- Catálogo ----------------------------------------------------------------------


class ServiceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceCategory
        fields = ["id", "name"]


class CategoryWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)


class CatalogItemSerializer(serializers.ModelSerializer):
    category = ServiceCategorySerializer(read_only=True, allow_null=True)

    class Meta:
        model = ServiceCatalogItem
        fields = [
            "id",
            "category",
            "code",
            "name",
            "default_price",
            "estimated_hours",
            "is_active",
        ]


class CatalogItemWriteSerializer(serializers.Serializer):
    category = TenantScopedRelatedField(
        queryset=ServiceCategory.objects.all(), required=False, allow_null=True
    )
    code = serializers.CharField(max_length=20, required=False, allow_blank=True)
    name = serializers.CharField(max_length=150)
    default_price = serializers.DecimalField(max_digits=16, decimal_places=2, min_value=0)
    estimated_hours = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    is_active = serializers.BooleanField(required=False)


# --- Linhas ------------------------------------------------------------------------


class LineSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    item_type = serializers.CharField()
    item_type_label = serializers.CharField(source="get_item_type_display")
    service_item = serializers.UUIDField(source="service_item_id", allow_null=True)
    part = serializers.UUIDField(source="part_id", allow_null=True)
    part_sku = serializers.CharField(source="part.sku", allow_null=True, default=None)
    description = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2)
    unit_price = serializers.DecimalField(max_digits=16, decimal_places=2)
    discount = serializers.DecimalField(max_digits=16, decimal_places=2)
    tax_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    line_subtotal = serializers.DecimalField(max_digits=16, decimal_places=2)
    line_tax = serializers.DecimalField(max_digits=16, decimal_places=2)
    line_total = serializers.DecimalField(max_digits=16, decimal_places=2)


class LineWriteSerializer(serializers.Serializer):
    """Preço e descrição vêm do catálogo quando omitidos; a taxa, da empresa."""

    item_type = serializers.ChoiceField(choices=ItemType.choices)
    service_item = TenantScopedRelatedField(
        queryset=ServiceCatalogItem.objects.filter(is_active=True), required=False, allow_null=True
    )
    part = TenantScopedRelatedField(
        queryset=Part.objects.filter(is_active=True), required=False, allow_null=True
    )
    description = serializers.CharField(max_length=200, required=False, allow_blank=True)
    quantity = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.01"), required=False
    )
    unit_price = serializers.DecimalField(
        max_digits=16, decimal_places=2, min_value=0, required=False
    )
    discount = serializers.DecimalField(
        max_digits=16, decimal_places=2, min_value=0, required=False
    )
    tax_rate = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False
    )


class OrderLineSerializer(LineSerializer):
    issued_quantity = serializers.DecimalField(max_digits=10, decimal_places=2)


class PartMoveLineSerializer(serializers.Serializer):
    item = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))


class PartMoveSerializer(serializers.Serializer):
    """Saída ou devolução de peças de linhas da OS (RF-SOR-10)."""

    lines = PartMoveLineSerializer(many=True, min_length=1)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


_TOTALS = ["subtotal", "discount_total", "tax_total", "total"]


# --- Orçamentos --------------------------------------------------------------------


class QuoteSerializer(serializers.ModelSerializer):
    workshop = SoWorkshopRef(read_only=True)
    customer = SoCustomerRef(read_only=True)
    vehicle = SoVehicleRef(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    service_order_number = serializers.CharField(
        source="service_order.number", read_only=True, allow_null=True, default=None
    )

    class Meta:
        model = Quote
        fields = [
            "id",
            "number",
            "revision",
            "workshop",
            "customer",
            "vehicle",
            "diagnostic",
            "service_order",
            "service_order_number",
            "status",
            "status_label",
            "valid_until",
            *_TOTALS,
            "created_at",
        ]


class QuoteDetailSerializer(QuoteSerializer):
    items = LineSerializer(many=True, read_only=True)
    decision_channel_label = serializers.CharField(
        source="get_decision_channel_display", read_only=True
    )

    class Meta(QuoteSerializer.Meta):
        fields = [
            *QuoteSerializer.Meta.fields,
            "notes",
            "items",
            "sent_at",
            "decided_at",
            "decision_channel",
            "decision_channel_label",
            "decided_by_name",
            "rejection_reason",
        ]


class QuoteCreateSerializer(serializers.Serializer):
    """Com `service_order` ou `diagnostic`, oficina/cliente/veículo vêm deles."""

    service_order = TenantScopedRelatedField(
        queryset=ServiceOrder.objects.all(), required=False, allow_null=True
    )
    diagnostic = TenantScopedRelatedField(
        queryset=Diagnostic.objects.all(), required=False, allow_null=True
    )
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all(), required=False)
    customer = TenantScopedRelatedField(queryset=Customer.objects.all(), required=False)
    vehicle = TenantScopedRelatedField(queryset=Vehicle.objects.all(), required=False)
    valid_until = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    items = LineWriteSerializer(many=True, required=False)


class QuoteUpdateSerializer(serializers.Serializer):
    valid_until = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    items = LineWriteSerializer(many=True, required=False)


class QuoteDecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    channel = serializers.ChoiceField(choices=DecisionChannel.choices)
    decided_by_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class OrderFromQuoteSerializer(serializers.Serializer):
    mileage_in = serializers.IntegerField(min_value=0, required=False)
    priority = serializers.ChoiceField(choices=Priority.choices, required=False)
    promised_at = serializers.DateTimeField(required=False, allow_null=True)
    responsible = TenantScopedRelatedField(
        queryset=Mechanic.objects.all(), required=False, allow_null=True
    )


# --- Ordens de serviço -------------------------------------------------------------


class TaskSerializer(serializers.ModelSerializer):
    mechanic = SoMechanicRef(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    worked_hours = serializers.SerializerMethodField()
    order_number = serializers.CharField(source="service_order.number", read_only=True)
    vehicle_plate = serializers.CharField(source="service_order.vehicle.plate", read_only=True)

    class Meta:
        model = ServiceOrderTask
        fields = [
            "id",
            "service_order",
            "order_number",
            "vehicle_plate",
            "mechanic",
            "title",
            "status",
            "status_label",
            "estimated_hours",
            "worked_hours",
            "running_since",
            "started_at",
            "finished_at",
            "notes",
        ]

    def get_worked_hours(self, obj) -> str:
        return str(services.worked_hours(obj))


class TaskWriteSerializer(serializers.Serializer):
    service_order = TenantScopedRelatedField(queryset=ServiceOrder.objects.all())
    mechanic = TenantScopedRelatedField(queryset=Mechanic.objects.all())
    title = serializers.CharField(max_length=200)
    service_item = TenantScopedRelatedField(
        queryset=ServiceCatalogItem.objects.all(), required=False, allow_null=True
    )
    estimated_hours = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=0, required=False, allow_null=True
    )


class TaskUpdateSerializer(serializers.Serializer):
    mechanic = TenantScopedRelatedField(queryset=Mechanic.objects.all(), required=False)
    title = serializers.CharField(max_length=200, required=False)
    estimated_hours = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class HistorySerializer(serializers.ModelSerializer):
    changed_by = serializers.CharField(source="changed_by.full_name", default=None)
    from_label = serializers.SerializerMethodField()
    to_label = serializers.SerializerMethodField()

    class Meta:
        model = ServiceOrderStatusHistory
        fields = [
            "from_status",
            "from_label",
            "to_status",
            "to_label",
            "changed_by",
            "reason",
            "created_at",
        ]

    def get_from_label(self, obj) -> str:
        return OrderStatus(obj.from_status).label if obj.from_status else ""

    def get_to_label(self, obj) -> str:
        return OrderStatus(obj.to_status).label


class OrderSerializer(serializers.ModelSerializer):
    workshop = SoWorkshopRef(read_only=True)
    customer = SoCustomerRef(read_only=True)
    vehicle = SoVehicleRef(read_only=True)
    responsible = SoMechanicRef(read_only=True, allow_null=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    priority_label = serializers.CharField(source="get_priority_display", read_only=True)

    class Meta:
        model = ServiceOrder
        fields = [
            "id",
            "number",
            "workshop",
            "customer",
            "vehicle",
            "diagnostic",
            "status",
            "status_label",
            "priority",
            "priority_label",
            "responsible",
            "mileage_in",
            "mileage_out",
            "received_at",
            "promised_at",
            "completed_at",
            "delivered_at",
            *_TOTALS,
        ]


class OrderDetailSerializer(OrderSerializer):
    items = OrderLineSerializer(many=True, read_only=True)
    tasks = TaskSerializer(many=True, read_only=True)
    history = HistorySerializer(many=True, read_only=True)
    quotes = QuoteSerializer(many=True, read_only=True)
    allowed_transitions = serializers.SerializerMethodField()
    worked_hours = serializers.SerializerMethodField()

    class Meta(OrderSerializer.Meta):
        fields = [
            *OrderSerializer.Meta.fields,
            "customer_notes",
            "internal_notes",
            "cancel_reason",
            "items",
            "tasks",
            "history",
            "quotes",
            "allowed_transitions",
            "worked_hours",
        ]

    def get_allowed_transitions(self, obj) -> list[str]:
        return sorted(services.MANUAL_TRANSITIONS[obj.status])

    def get_worked_hours(self, obj) -> str:
        return str(services.order_worked_hours(obj))


class OrderCreateSerializer(serializers.Serializer):
    """Com `diagnostic`, oficina/cliente/veículo/quilometragem vêm do diagnóstico."""

    diagnostic = TenantScopedRelatedField(
        queryset=Diagnostic.objects.all(), required=False, allow_null=True
    )
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all(), required=False)
    customer = TenantScopedRelatedField(queryset=Customer.objects.all(), required=False)
    vehicle = TenantScopedRelatedField(queryset=Vehicle.objects.all(), required=False)
    mileage_in = serializers.IntegerField(min_value=0, max_value=5_000_000, required=False)
    mileage_override_reason = serializers.CharField(
        max_length=255, required=False, allow_blank=True
    )
    priority = serializers.ChoiceField(choices=Priority.choices, required=False)
    promised_at = serializers.DateTimeField(required=False, allow_null=True)
    responsible = TenantScopedRelatedField(
        queryset=Mechanic.objects.all(), required=False, allow_null=True
    )
    customer_notes = serializers.CharField(required=False, allow_blank=True)
    internal_notes = serializers.CharField(required=False, allow_blank=True)


class OrderUpdateSerializer(serializers.Serializer):
    priority = serializers.ChoiceField(choices=Priority.choices, required=False)
    promised_at = serializers.DateTimeField(required=False, allow_null=True)
    responsible = TenantScopedRelatedField(
        queryset=Mechanic.objects.all(), required=False, allow_null=True
    )
    customer_notes = serializers.CharField(required=False, allow_blank=True)
    internal_notes = serializers.CharField(required=False, allow_blank=True)


class OrderTransitionSerializer(serializers.Serializer):
    to = serializers.ChoiceField(choices=OrderStatus.choices)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    mileage_out = serializers.IntegerField(min_value=0, required=False)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)
