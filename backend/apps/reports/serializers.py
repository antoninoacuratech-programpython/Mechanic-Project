from rest_framework import serializers

from apps.core.models import AuditLog

_M = {"max_digits": 18, "decimal_places": 2}


class MethodTotalSerializer(serializers.Serializer):
    method = serializers.CharField()
    method_label = serializers.CharField()
    received = serializers.DecimalField(**_M)
    reversed = serializers.DecimalField(**_M)
    net = serializers.DecimalField(**_M)


class FinancialReportSerializer(serializers.Serializer):
    invoices_issued = serializers.IntegerField()
    invoiced_total = serializers.DecimalField(**_M)
    invoices_cancelled = serializers.IntegerField()
    invoices_without_fiscal_number = serializers.IntegerField()
    methods = MethodTotalSerializer(many=True)
    received_net = serializers.DecimalField(**_M)
    debts_count = serializers.IntegerField()
    debts_total = serializers.DecimalField(**_M)
    debts_overdue = serializers.DecimalField(**_M)


class StatusCountSerializer(serializers.Serializer):
    status = serializers.CharField()
    status_label = serializers.CharField()
    count = serializers.IntegerField()


class OrdersReportSerializer(serializers.Serializer):
    opened = serializers.IntegerField()
    completed = serializers.IntegerField()
    delivered = serializers.IntegerField()
    delivered_total = serializers.DecimalField(**_M)
    cancelled = serializers.IntegerField()
    average_days_to_complete = serializers.FloatField(allow_null=True)
    open_by_status = StatusCountSerializer(many=True)
    quotes_created = serializers.IntegerField()
    quotes_approved = serializers.IntegerField()
    quotes_rejected = serializers.IntegerField()
    quote_approval_rate = serializers.FloatField(allow_null=True)
    quality_approved = serializers.IntegerField()
    quality_rejected = serializers.IntegerField()


class ProductivityRowSerializer(serializers.Serializer):
    mechanic = serializers.UUIDField()
    name = serializers.CharField()
    tasks_completed = serializers.IntegerField()
    hours_worked = serializers.FloatField()
    orders_delivered = serializers.IntegerField()
    labour = serializers.DecimalField(**_M)
    quality_rejections = serializers.IntegerField()


class ConsumedPartSerializer(serializers.Serializer):
    part = serializers.UUIDField()
    sku = serializers.CharField()
    name = serializers.CharField()
    unit = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3)
    cost = serializers.DecimalField(**_M)


class InventoryReportSerializer(serializers.Serializer):
    stock_value = serializers.DecimalField(**_M)
    active_parts = serializers.IntegerField()
    parts_below_min = serializers.IntegerField()
    consumed_cost = serializers.DecimalField(**_M)
    top_consumed = ConsumedPartSerializer(many=True)
    purchases_received = serializers.DecimalField(**_M)
    adjustment_losses = serializers.DecimalField(**_M)
    adjustment_gains = serializers.DecimalField(**_M)


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            "id",
            "created_at",
            "actor_id",
            "actor_email",
            "action",
            "entity_type",
            "entity_id",
            "changes",
            "ip_address",
            "user_agent",
        ]
