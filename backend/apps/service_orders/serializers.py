from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.fields import BulkListSerializer, BulkRelatedField, RelatedField
from apps.customers.models import Customer
from apps.diagnostics.models import Diagnostic
from apps.inventory.models import Part
from apps.mechanics.models import Mechanic
from apps.vehicles.models import Vehicle

from . import services
from .models import (
    DecisionChannel,
    FuelLevel,
    ItemType,
    OrderStatus,
    PartRequest,
    Priority,
    QualityCheck,
    Quote,
    ReceptionPhoto,
    ServiceCatalogItem,
    ServiceCategory,
    ServiceOrder,
    ServiceOrderItem,
    ServiceOrderStatusHistory,
    ServiceOrderTask,
)


class _Ref(serializers.Serializer):
    id = serializers.UUIDField()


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
    category = RelatedField(queryset=ServiceCategory.objects.all(), required=False, allow_null=True)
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
    """Preço e descrição vêm do catálogo quando omitidos; a taxa, da oficina."""

    item_type = serializers.ChoiceField(choices=ItemType.choices)
    # Resolvidos em bloco para todas as linhas (BulkListSerializer): uma consulta por
    # campo em vez de uma por linha; ids inexistentes/inactivos dão o mesmo erro.
    service_item = BulkRelatedField(
        queryset=ServiceCatalogItem.objects.filter(is_active=True), required=False, allow_null=True
    )
    part = BulkRelatedField(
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

    class Meta:
        list_serializer_class = BulkListSerializer


class OrderLineSerializer(LineSerializer):
    issued_quantity = serializers.DecimalField(max_digits=10, decimal_places=2)


class PartMoveLineSerializer(serializers.Serializer):
    item = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))


class PartMoveSerializer(serializers.Serializer):
    """Saída ou devolução de peças de linhas da OS."""

    lines = PartMoveLineSerializer(many=True, min_length=1)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


_TOTALS = ["subtotal", "discount_total", "tax_total", "total"]


# --- Orçamentos --------------------------------------------------------------------


class QuoteSerializer(serializers.ModelSerializer):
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
    discount_percent = serializers.SerializerMethodField()
    discount_approval_label = serializers.CharField(
        source="get_discount_approval_display", read_only=True
    )
    discount_requested_by = serializers.CharField(
        source="discount_requested_by.full_name", read_only=True, default=None
    )
    discount_decided_by = serializers.CharField(
        source="discount_decided_by.full_name", read_only=True, default=None
    )
    decision_proof_content_type = serializers.CharField(
        source="decision_proof.content_type", read_only=True, default=None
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
            "decision_proof_content_type",
            "discount_percent",
            "discount_approval",
            "discount_approval_label",
            "discount_requested_by",
            "discount_requested_at",
            "discount_request_note",
            "discount_decided_by",
            "discount_decided_at",
            "discount_decision_note",
            "discount_approved_percent",
        ]

    def get_discount_percent(self, obj) -> str:
        return str(services.quote_discount_percent(obj))


class QuoteCreateSerializer(serializers.Serializer):
    """Com `service_order` ou `diagnostic`, cliente/veículo vêm deles."""

    service_order = RelatedField(
        queryset=ServiceOrder.objects.all(), required=False, allow_null=True
    )
    diagnostic = RelatedField(queryset=Diagnostic.objects.all(), required=False, allow_null=True)
    customer = RelatedField(queryset=Customer.objects.all(), required=False)
    vehicle = RelatedField(queryset=Vehicle.objects.all(), required=False)
    valid_until = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    items = LineWriteSerializer(many=True, required=False)


class QuoteUpdateSerializer(serializers.Serializer):
    valid_until = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    items = LineWriteSerializer(many=True, required=False)


class QuoteDecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    channel = serializers.ChoiceField(
        choices=DecisionChannel.choices, required=False, allow_blank=True, default=""
    )
    decided_by_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class DiscountRequestSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class DiscountDecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class ProofUploadSerializer(serializers.Serializer):
    file = serializers.FileField()


class PartRequestSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    order_number = serializers.CharField(source="service_order.number", read_only=True)
    vehicle_plate = serializers.CharField(source="service_order.vehicle.plate", read_only=True)
    description = serializers.CharField(source="item.description", read_only=True)
    part = serializers.UUIDField(source="item.part_id", read_only=True)
    part_sku = serializers.CharField(source="item.part.sku", read_only=True, default=None)
    part_location = serializers.CharField(source="item.part.location", read_only=True, default="")
    part_unit = serializers.CharField(source="item.part.unit", read_only=True, default="")
    stock_quantity = serializers.DecimalField(
        source="item.part.quantity", max_digits=12, decimal_places=3, read_only=True, default=None
    )
    task_title = serializers.CharField(source="task.title", read_only=True, default=None)
    purchase_order = serializers.UUIDField(
        source="purchase_item.purchase_order_id", read_only=True, default=None
    )
    purchase_order_number = serializers.CharField(
        source="purchase_item.purchase_order.number", read_only=True, default=None
    )
    requested_by = serializers.CharField(source="requested_by.full_name", default=None)
    validated_by = serializers.CharField(source="validated_by.full_name", default=None)
    reserved_by = serializers.CharField(source="reserved_by.full_name", default=None)
    delivered_by = serializers.CharField(source="delivered_by.full_name", default=None)

    class Meta:
        model = PartRequest
        fields = [
            "id",
            "service_order",
            "order_number",
            "vehicle_plate",
            "item",
            "description",
            "part",
            "part_sku",
            "part_location",
            "part_unit",
            "stock_quantity",
            "task",
            "task_title",
            "purchase_order",
            "purchase_order_number",
            "quantity",
            "status",
            "status_label",
            "note",
            "status_note",
            "requested_by",
            "created_at",
            "validated_by",
            "validated_at",
            "reserved_by",
            "reserved_at",
            "delivered_by",
            "delivered_at",
            "closed_at",
        ]


class PartRequestWriteSerializer(serializers.Serializer):
    service_order = RelatedField(queryset=ServiceOrder.objects.all())
    item = RelatedField(queryset=ServiceOrderItem.objects.all())
    task = RelatedField(queryset=ServiceOrderTask.objects.all(), required=False, allow_null=True)
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class PartRequestDecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class OptionalReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class OrderFromQuoteSerializer(serializers.Serializer):
    mileage_in = serializers.IntegerField(min_value=0, required=False)
    priority = serializers.ChoiceField(choices=Priority.choices, required=False)
    promised_at = serializers.DateTimeField(required=False, allow_null=True)
    responsible = RelatedField(queryset=Mechanic.objects.all(), required=False, allow_null=True)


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
    service_order = RelatedField(queryset=ServiceOrder.objects.all())
    mechanic = RelatedField(queryset=Mechanic.objects.all())
    title = serializers.CharField(max_length=200)
    service_item = RelatedField(
        queryset=ServiceCatalogItem.objects.all(), required=False, allow_null=True
    )
    estimated_hours = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=0, required=False, allow_null=True
    )


class TaskUpdateSerializer(serializers.Serializer):
    mechanic = RelatedField(queryset=Mechanic.objects.all(), required=False)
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


class OrderBillingSerializer(serializers.Serializer):
    status = serializers.CharField()
    balance = serializers.DecimalField(max_digits=16, decimal_places=2)
    credit_authorized = serializers.BooleanField()


class OrderSerializer(serializers.ModelSerializer):
    customer = SoCustomerRef(read_only=True)
    vehicle = SoVehicleRef(read_only=True)
    responsible = SoMechanicRef(read_only=True, allow_null=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    priority_label = serializers.CharField(source="get_priority_display", read_only=True)
    billing = serializers.SerializerMethodField()

    class Meta:
        model = ServiceOrder
        fields = [
            "id",
            "number",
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
            "reception_validated_at",
            *_TOTALS,
            "billing",
        ]

    @extend_schema_field(OrderBillingSerializer(allow_null=True))
    def get_billing(self, obj) -> dict | None:
        """Cobrança do documento em vigor (só na lista; nulo sem documento)."""
        status = getattr(obj, "invoice_status", None)
        if status is None:
            return None
        return {
            "status": status,
            "balance": f"{obj.invoice_balance:.2f}",
            "credit_authorized": obj.invoice_credit,
        }


class ReceptionPhotoSerializer(serializers.ModelSerializer):
    content_type = serializers.CharField(source="file.content_type")
    size = serializers.IntegerField(source="file.size")

    class Meta:
        model = ReceptionPhoto
        fields = ["id", "service_order", "caption", "content_type", "size", "created_at"]


class ReceptionPhotoUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    caption = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class QualityCheckSerializer(serializers.ModelSerializer):
    result_label = serializers.CharField(source="get_result_display", read_only=True)
    inspector = serializers.CharField(source="inspector.full_name", default=None)

    class Meta:
        model = QualityCheck
        fields = [
            "id",
            "result",
            "result_label",
            "items",
            "road_test",
            "notes",
            "inspector",
            "created_at",
        ]


class QualityItemSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=120)
    ok = serializers.BooleanField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class QualityCheckWriteSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    items = QualityItemSerializer(many=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    road_test = serializers.BooleanField(required=False, default=False)
    mileage_out = serializers.IntegerField(min_value=0, required=False, allow_null=True)


class OrderDetailSerializer(OrderSerializer):
    items = OrderLineSerializer(many=True, read_only=True)
    fuel_level_label = serializers.CharField(source="get_fuel_level_display", read_only=True)
    reception_validated_by = serializers.CharField(
        source="reception_validated_by.full_name", read_only=True, default=None
    )
    reception_photos = ReceptionPhotoSerializer(many=True, read_only=True)
    quality_checks = QualityCheckSerializer(many=True, read_only=True)
    tasks = TaskSerializer(many=True, read_only=True)
    history = HistorySerializer(many=True, read_only=True)
    quotes = QuoteSerializer(many=True, read_only=True)
    allowed_transitions = serializers.SerializerMethodField()
    worked_hours = serializers.SerializerMethodField()
    exceptional_start_by = serializers.CharField(
        source="exceptional_start_by.full_name", read_only=True, default=None
    )

    class Meta(OrderSerializer.Meta):
        fields = [
            *OrderSerializer.Meta.fields,
            "customer_notes",
            "internal_notes",
            "customer_complaint",
            "fuel_level",
            "fuel_level_label",
            "condition_notes",
            "belongings",
            "reception_validated_by",
            "reception_photos",
            "cancel_reason",
            "exceptional_start_reason",
            "exceptional_start_by",
            "exceptional_start_at",
            "quality_checks",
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
        # Usa as tarefas prefetchadas (as mesmas do campo `tasks`): sem consulta extra.
        return str(services.order_worked_hours(obj))


class OrderCreateSerializer(serializers.Serializer):
    """Com `diagnostic`, cliente/veículo/quilometragem vêm do diagnóstico."""

    diagnostic = RelatedField(queryset=Diagnostic.objects.all(), required=False, allow_null=True)
    customer = RelatedField(queryset=Customer.objects.all(), required=False)
    vehicle = RelatedField(queryset=Vehicle.objects.all(), required=False)
    mileage_in = serializers.IntegerField(min_value=0, max_value=5_000_000, required=False)
    mileage_override_reason = serializers.CharField(
        max_length=255, required=False, allow_blank=True
    )
    priority = serializers.ChoiceField(choices=Priority.choices, required=False)
    promised_at = serializers.DateTimeField(required=False, allow_null=True)
    responsible = RelatedField(queryset=Mechanic.objects.all(), required=False, allow_null=True)
    customer_notes = serializers.CharField(required=False, allow_blank=True)
    internal_notes = serializers.CharField(required=False, allow_blank=True)
    customer_complaint = serializers.CharField(required=False, allow_blank=True)
    fuel_level = serializers.ChoiceField(
        choices=FuelLevel.choices, required=False, allow_blank=True
    )
    condition_notes = serializers.CharField(required=False, allow_blank=True)
    belongings = serializers.CharField(required=False, allow_blank=True)


class OrderUpdateSerializer(serializers.Serializer):
    priority = serializers.ChoiceField(choices=Priority.choices, required=False)
    promised_at = serializers.DateTimeField(required=False, allow_null=True)
    responsible = RelatedField(queryset=Mechanic.objects.all(), required=False, allow_null=True)
    customer_notes = serializers.CharField(required=False, allow_blank=True)
    internal_notes = serializers.CharField(required=False, allow_blank=True)
    customer_complaint = serializers.CharField(required=False, allow_blank=True)
    fuel_level = serializers.ChoiceField(
        choices=FuelLevel.choices, required=False, allow_blank=True
    )
    condition_notes = serializers.CharField(required=False, allow_blank=True)
    belongings = serializers.CharField(required=False, allow_blank=True)


class OrderTransitionSerializer(serializers.Serializer):
    to = serializers.ChoiceField(choices=OrderStatus.choices)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    mileage_out = serializers.IntegerField(min_value=0, required=False)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)
