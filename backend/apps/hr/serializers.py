from rest_framework import serializers

from apps.accounts.models import User
from apps.core.fields import RelatedField
from apps.mechanics.models import Mechanic

from .models import Compensation


class CompensationSerializer(serializers.ModelSerializer):
    person = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()

    class Meta:
        model = Compensation
        fields = [
            "id",
            "user",
            "mechanic",
            "person",
            "base_salary",
            "commission_rate",
            "valid_from",
            "notes",
            "created_by",
            "created_at",
        ]

    def get_person(self, obj) -> str:
        return obj.user.full_name if obj.user_id else obj.mechanic.full_name

    def get_created_by(self, obj) -> str | None:
        return obj.created_by.full_name if obj.created_by else None


class CompensationWriteSerializer(serializers.Serializer):
    user = RelatedField(queryset=User.objects.all(), required=False, allow_null=True)
    mechanic = RelatedField(queryset=Mechanic.objects.all(), required=False, allow_null=True)
    base_salary = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    commission_rate = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False
    )
    valid_from = serializers.DateField()
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True)


class CurrentCompensationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    base_salary = serializers.DecimalField(max_digits=14, decimal_places=2)
    commission_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    valid_from = serializers.DateField()


class StaffSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["user", "mechanic"])
    id = serializers.UUIDField()
    name = serializers.CharField()
    role = serializers.CharField()
    email = serializers.CharField()
    current = CurrentCompensationSerializer(allow_null=True)


class PayrollRowSerializer(serializers.Serializer):
    compensation = serializers.UUIDField()
    name = serializers.CharField()
    role = serializers.CharField()
    email = serializers.CharField()
    base_salary = serializers.DecimalField(max_digits=14, decimal_places=2)
    commission_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    valid_from = serializers.DateField()
    orders = serializers.IntegerField()
    labour = serializers.DecimalField(max_digits=16, decimal_places=2)
    commission = serializers.DecimalField(max_digits=16, decimal_places=2)
    total = serializers.DecimalField(max_digits=16, decimal_places=2)


class PayrollSerializer(serializers.Serializer):
    year = serializers.IntegerField()
    month = serializers.IntegerField()
    rows = PayrollRowSerializer(many=True)
    base_total = serializers.DecimalField(max_digits=16, decimal_places=2)
    commission_total = serializers.DecimalField(max_digits=16, decimal_places=2)
    total = serializers.DecimalField(max_digits=16, decimal_places=2)
