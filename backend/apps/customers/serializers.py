from rest_framework import serializers

from apps.core.fields import TenantScopedRelatedField

from .models import Customer, CustomerContact, CustomerType


class CustomerContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerContact
        fields = ["id", "customer", "name", "role", "phone", "email", "created_at"]
        read_only_fields = ["id", "customer", "created_at"]


class CustomerSerializer(serializers.ModelSerializer):
    customer_type_label = serializers.CharField(source="get_customer_type_display", read_only=True)
    vehicle_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Customer
        fields = [
            "id",
            "customer_type",
            "customer_type_label",
            "name",
            "nif",
            "id_document_number",
            "phone",
            "email",
            "address",
            "notes",
            "marketing_consent",
            "is_active",
            "vehicle_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CustomerDetailSerializer(CustomerSerializer):
    contacts = CustomerContactSerializer(many=True, read_only=True)

    class Meta(CustomerSerializer.Meta):
        fields = [*CustomerSerializer.Meta.fields, "contacts"]
        read_only_fields = fields


class CustomerWriteSerializer(serializers.Serializer):
    customer_type = serializers.ChoiceField(choices=CustomerType.choices, required=False)
    name = serializers.CharField(max_length=200)
    nif = serializers.CharField(max_length=20, required=False, allow_blank=True)
    id_document_number = serializers.CharField(max_length=30, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    marketing_consent = serializers.BooleanField(required=False)
    confirm_duplicate = serializers.BooleanField(
        required=False,
        default=False,
        help_text="Confirma a gravação quando o telefone já pertence a outro cliente.",
    )


class ContactWriteSerializer(serializers.Serializer):
    customer = TenantScopedRelatedField(queryset=Customer.objects.all())
    name = serializers.CharField(max_length=150)
    role = serializers.CharField(max_length=100, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)


class ContactUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    role = serializers.CharField(max_length=100, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
