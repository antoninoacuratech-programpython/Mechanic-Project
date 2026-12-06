from rest_framework import serializers

from apps.core.fields import RelatedField
from apps.service_orders.models import ServiceOrder

from .models import Invoice, InvoiceLine, Payment, PaymentMethod


def _name(user) -> str | None:
    return user.full_name if user else None


class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = [
            "id",
            "item_type",
            "description",
            "quantity",
            "unit_price",
            "discount",
            "tax_rate",
            "line_subtotal",
            "line_tax",
            "line_total",
        ]


class PaymentSerializer(serializers.ModelSerializer):
    method_label = serializers.CharField(source="get_method_display", read_only=True)
    received_by = serializers.SerializerMethodField()
    reversed_by = serializers.SerializerMethodField()
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)
    service_order_number = serializers.CharField(
        source="invoice.service_order.number", read_only=True
    )
    customer_name = serializers.CharField(source="invoice.customer_name", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "number",
            "invoice",
            "invoice_number",
            "service_order_number",
            "customer_name",
            "amount",
            "method",
            "method_label",
            "reference",
            "notes",
            "received_by",
            "received_at",
            "reversed_at",
            "reversed_by",
            "reversal_reason",
        ]

    def get_received_by(self, obj) -> str | None:
        return _name(obj.received_by)

    def get_reversed_by(self, obj) -> str | None:
        return _name(obj.reversed_by)


class InvoiceSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    balance = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    service_order_number = serializers.CharField(source="service_order.number", read_only=True)
    credit_authorized = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "number",
            "service_order",
            "service_order_number",
            "customer",
            "customer_name",
            "vehicle_plate",
            "status",
            "status_label",
            "total",
            "paid_amount",
            "balance",
            "due_date",
            "fiscal_number",
            "credit_authorized",
            "created_at",
        ]

    def get_credit_authorized(self, obj) -> bool:
        return obj.credit_authorized_at is not None


class InvoiceDetailSerializer(InvoiceSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)
    payments = serializers.SerializerMethodField()
    issued_by = serializers.SerializerMethodField()
    credit_authorized_by = serializers.SerializerMethodField()
    cancelled_by = serializers.SerializerMethodField()
    replaces_number = serializers.CharField(source="replaces.number", read_only=True, default=None)
    replaced_by_number = serializers.SerializerMethodField()

    class Meta(InvoiceSerializer.Meta):
        fields = [
            *InvoiceSerializer.Meta.fields,
            "issuer_name",
            "issuer_nif",
            "issuer_address",
            "customer_nif",
            "customer_address",
            "vehicle_description",
            "subtotal",
            "discount_total",
            "tax_total",
            "notes",
            "issued_by",
            "credit_reason",
            "credit_authorized_by",
            "credit_authorized_at",
            "cancel_reason",
            "cancelled_by",
            "cancelled_at",
            "replaces",
            "replaces_number",
            "replaced_by_number",
            "lines",
            "payments",
        ]

    def get_issued_by(self, obj) -> str | None:
        return _name(obj.issued_by)

    def get_credit_authorized_by(self, obj) -> str | None:
        return _name(obj.credit_authorized_by)

    def get_cancelled_by(self, obj) -> str | None:
        return _name(obj.cancelled_by)

    def get_replaced_by_number(self, obj) -> str | None:
        replaced = getattr(obj, "replaced_by", None)
        return replaced.number if replaced else None

    def get_payments(self, obj) -> list[dict]:
        return PaymentSerializer(
            sorted(obj.payments.all(), key=lambda p: p.received_at), many=True
        ).data


class InvoiceIssueSerializer(serializers.Serializer):
    service_order = RelatedField(queryset=ServiceOrder.objects.all())
    due_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    fiscal_number = serializers.CharField(max_length=60, required=False, allow_blank=True)


class FiscalNumberSerializer(serializers.Serializer):
    fiscal_number = serializers.CharField(max_length=60, allow_blank=True)


class InvoiceReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, allow_blank=True)


class CreditSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, allow_blank=True)
    due_date = serializers.DateField(required=False, allow_null=True)


class PaymentWriteSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=16, decimal_places=2)
    method = serializers.ChoiceField(choices=PaymentMethod.choices)
    reference = serializers.CharField(max_length=100, required=False, allow_blank=True)
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True)


class DebtSerializer(serializers.Serializer):
    customer_id = serializers.UUIDField()
    customer_name = serializers.CharField()
    invoices = serializers.IntegerField()
    overdue = serializers.IntegerField()
    total = serializers.DecimalField(max_digits=16, decimal_places=2)
    paid = serializers.DecimalField(max_digits=16, decimal_places=2)
    balance = serializers.SerializerMethodField()

    def get_balance(self, obj) -> str:
        return f"{obj['total'] - obj['paid']:.2f}"


class CashMethodSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=PaymentMethod.choices)
    method_label = serializers.SerializerMethodField()
    count = serializers.IntegerField()
    received = serializers.DecimalField(max_digits=16, decimal_places=2)
    reversed = serializers.DecimalField(max_digits=16, decimal_places=2)
    net = serializers.DecimalField(max_digits=16, decimal_places=2)

    def get_method_label(self, obj) -> str:
        return PaymentMethod(obj["method"]).label


class CashSummarySerializer(serializers.Serializer):
    date = serializers.DateField()
    methods = CashMethodSerializer(many=True)
    received = serializers.DecimalField(max_digits=16, decimal_places=2)
    reversed = serializers.DecimalField(max_digits=16, decimal_places=2)
    net = serializers.DecimalField(max_digits=16, decimal_places=2)
