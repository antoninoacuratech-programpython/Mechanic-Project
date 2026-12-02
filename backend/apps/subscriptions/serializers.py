from rest_framework import serializers

from apps.tenants.models import Tenant

from .models import Plan, Subscription
from .usage import current_usage


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = [
            "id",
            "code",
            "name",
            "monthly_price",
            "trial_days",
            "max_workshops",
            "max_users",
            "max_orders_month",
            "max_storage_mb",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class PlanUpdateSerializer(PlanSerializer):
    class Meta(PlanSerializer.Meta):
        read_only_fields = ["id", "code", "created_at"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Subscription
        fields = [
            "id",
            "plan",
            "status",
            "status_label",
            "trial_ends_at",
            "current_period_start",
            "current_period_end",
            "cancelled_at",
        ]
        read_only_fields = fields


class SubscriptionWithUsageSerializer(SubscriptionSerializer):
    usage = serializers.SerializerMethodField(
        help_text="Utilização actual por recurso (max_workshops, max_users, ...)."
    )

    class Meta(SubscriptionSerializer.Meta):
        fields = [*SubscriptionSerializer.Meta.fields, "usage"]
        read_only_fields = fields

    def get_usage(self, subscription: Subscription) -> dict[str, int]:
        return current_usage(subscription.tenant)


class PlatformTenantSerializer(serializers.ModelSerializer):
    subscription = SubscriptionSerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Tenant
        fields = [
            "id",
            "legal_name",
            "trade_name",
            "nif",
            "slug",
            "status",
            "status_label",
            "email",
            "phone",
            "subscription",
            "created_at",
        ]
        read_only_fields = fields


class OnboardTenantSerializer(serializers.Serializer):
    legal_name = serializers.CharField(max_length=200)
    trade_name = serializers.CharField(max_length=200)
    nif = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    plan = serializers.SlugRelatedField(slug_field="code", queryset=Plan.objects.all())


class ChangePlanSerializer(serializers.Serializer):
    plan = serializers.SlugRelatedField(slug_field="code", queryset=Plan.objects.all())


class ActivateSerializer(serializers.Serializer):
    months = serializers.IntegerField(min_value=1, max_value=36, default=1)
