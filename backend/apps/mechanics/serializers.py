from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.core.fields import TenantScopedRelatedField
from apps.workshops.models import Workshop

from .models import Absence, Mechanic, MechanicSpecialty, SkillLevel, Specialty, WorkSchedule

User = get_user_model()


class SpecialtySerializer(serializers.ModelSerializer):
    class Meta:
        model = Specialty
        fields = ["id", "name", "is_active"]


class SpecialtyWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)
    is_active = serializers.BooleanField(required=False)


class SkillSerializer(serializers.ModelSerializer):
    specialty = SpecialtySerializer(read_only=True)
    level_label = serializers.CharField(source="get_level_display", read_only=True)

    class Meta:
        model = MechanicSpecialty
        fields = ["specialty", "level", "level_label"]


class SkillWriteSerializer(serializers.Serializer):
    specialty = TenantScopedRelatedField(queryset=Specialty.objects.all())
    level = serializers.ChoiceField(choices=SkillLevel.choices)


class WorkshopRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workshop
        fields = ["id", "name", "code"]


class UserRefSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "full_name", "email"]


class MechanicSerializer(serializers.ModelSerializer):
    """`hourly_cost` só é incluído quando o contexto indica `show_cost` (mechanics.cost)."""

    workshop = WorkshopRefSerializer(read_only=True)
    user = UserRefSerializer(read_only=True)
    skills = SkillSerializer(many=True, read_only=True)

    class Meta:
        model = Mechanic
        fields = [
            "id",
            "workshop",
            "user",
            "full_name",
            "phone",
            "employee_code",
            "hourly_cost",
            "notes",
            "skills",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get("show_cost"):
            data.pop("hourly_cost", None)
        return data


class MechanicWriteSerializer(serializers.Serializer):
    workshop = TenantScopedRelatedField(queryset=Workshop.objects.all())
    # O utilizador é validado no service (tem de ser membro activo da empresa).
    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
        error_messages={"does_not_exist": "Registo não encontrado."},
    )
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    employee_code = serializers.CharField(max_length=20, required=False, allow_blank=True)
    hourly_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    notes = serializers.CharField(required=False, allow_blank=True)
    specialties = SkillWriteSerializer(many=True, required=False)


class ScheduleSlotSerializer(serializers.ModelSerializer):
    weekday_label = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = WorkSchedule
        fields = ["weekday", "weekday_label", "start_time", "end_time"]


class ScheduleSlotWriteSerializer(serializers.Serializer):
    weekday = serializers.IntegerField(min_value=0, max_value=6)
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()


class ScheduleWriteSerializer(serializers.Serializer):
    slots = ScheduleSlotWriteSerializer(many=True)


class AbsenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Absence
        fields = ["id", "mechanic", "start_at", "end_at", "reason", "created_at"]


class AbsenceWriteSerializer(serializers.Serializer):
    mechanic = TenantScopedRelatedField(queryset=Mechanic.objects.all())
    start_at = serializers.DateTimeField()
    end_at = serializers.DateTimeField()
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True)


class CandidateSerializer(serializers.Serializer):
    """Membro da equipa que pode ser ligado a um perfil de mecânico."""

    user_id = serializers.UUIDField(source="user.id")
    full_name = serializers.CharField(source="user.full_name")
    email = serializers.EmailField(source="user.email")
    role = serializers.CharField()
    role_label = serializers.CharField(source="get_role_display")
