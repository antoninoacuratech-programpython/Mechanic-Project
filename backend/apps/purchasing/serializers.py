from rest_framework import serializers

from apps.core.fields import RelatedField
from apps.inventory.models import Part
from apps.service_orders.models import PartRequest

from .models import GoodsReceipt, PurchaseOrder, PurchaseOrderItem, Supplier


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = [
            "id",
            "name",
            "nif",
            "phone",
            "email",
            "contact_name",
            "address",
            "notes",
            "is_active",
            "created_at",
        ]


class SupplierWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    nif = serializers.CharField(max_length=20, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    contact_name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class _SupplierRef(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()


class PurchaseItemSerializer(serializers.ModelSerializer):
    part_sku = serializers.CharField(source="part.sku", read_only=True)
    part_name = serializers.CharField(source="part.name", read_only=True)
    part_unit = serializers.CharField(source="part.unit", read_only=True)
    part_requests = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseOrderItem
        fields = [
            "id",
            "part",
            "part_sku",
            "part_name",
            "part_unit",
            "quantity",
            "unit_cost",
            "received_quantity",
            "part_requests",
        ]

    def get_part_requests(self, obj) -> list[dict]:
        return [
            {"id": str(r.id), "order_number": r.service_order.number, "quantity": str(r.quantity)}
            for r in obj.part_requests.all()
        ]


class PurchaseOrderSerializer(serializers.ModelSerializer):
    supplier = _SupplierRef(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = [
            "id",
            "number",
            "supplier",
            "status",
            "status_label",
            "expected_date",
            "total",
            "created_at",
        ]


class ReceiptSerializer(serializers.ModelSerializer):
    received_by = serializers.CharField(source="received_by.full_name", default=None)
    lines = serializers.SerializerMethodField()

    class Meta:
        model = GoodsReceipt
        fields = ["id", "supplier_document", "notes", "received_by", "created_at", "lines"]

    def get_lines(self, obj) -> list[dict]:
        return [
            {
                "part_name": line.order_item.part.name,
                "quantity": str(line.quantity),
                "unit_cost": str(line.unit_cost),
            }
            for line in obj.items.all()
        ]


class PurchaseOrderDetailSerializer(PurchaseOrderSerializer):
    items = PurchaseItemSerializer(many=True, read_only=True)
    receipts = ReceiptSerializer(many=True, read_only=True)
    created_by = serializers.CharField(source="created_by.full_name", default=None)
    submitted_by = serializers.CharField(source="submitted_by.full_name", default=None)
    decided_by = serializers.CharField(source="decided_by.full_name", default=None)

    class Meta(PurchaseOrderSerializer.Meta):
        fields = [
            *PurchaseOrderSerializer.Meta.fields,
            "notes",
            "items",
            "receipts",
            "created_by",
            "submitted_by",
            "submitted_at",
            "decided_by",
            "decided_at",
            "decision_note",
        ]


class PurchaseLineWriteSerializer(serializers.Serializer):
    part = RelatedField(queryset=Part.objects.all())
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=0)
    unit_cost = serializers.DecimalField(
        max_digits=16, decimal_places=2, min_value=0, required=False, allow_null=True
    )


class PurchaseOrderWriteSerializer(serializers.Serializer):
    supplier = RelatedField(queryset=Supplier.objects.all())
    items = PurchaseLineWriteSerializer(many=True, required=False)
    part_requests = serializers.PrimaryKeyRelatedField(
        queryset=PartRequest.objects.all(), many=True, required=False
    )
    expected_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class PurchaseOrderUpdateSerializer(serializers.Serializer):
    supplier = RelatedField(queryset=Supplier.objects.all(), required=False)
    items = PurchaseLineWriteSerializer(many=True, required=False)
    expected_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class PurchaseDecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class PurchaseCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class GoodsReceiveLineSerializer(serializers.Serializer):
    item = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    unit_cost = serializers.DecimalField(
        max_digits=16, decimal_places=2, min_value=0, required=False, allow_null=True
    )


class GoodsReceiveSerializer(serializers.Serializer):
    lines = GoodsReceiveLineSerializer(many=True)
    supplier_document = serializers.CharField(max_length=60, required=False, allow_blank=True)
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True)
