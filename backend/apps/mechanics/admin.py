from django.contrib import admin

from .models import Absence, Mechanic, MechanicSpecialty, Specialty, WorkSchedule


class _ReadOnlyCreate(admin.ModelAdmin):
    """Registos de empresa criam-se pela API (services com validação e auditoria)."""

    def has_add_permission(self, request):
        return False


class SkillInline(admin.TabularInline):
    model = MechanicSpecialty
    extra = 0
    fields = ["specialty", "level"]


class ScheduleInline(admin.TabularInline):
    model = WorkSchedule
    extra = 0
    fields = ["weekday", "start_time", "end_time"]


@admin.register(Mechanic)
class MechanicAdmin(_ReadOnlyCreate):
    list_display = ["full_name", "workshop", "tenant", "employee_code", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["full_name", "employee_code", "phone"]
    list_select_related = ["workshop", "tenant"]
    inlines = [SkillInline, ScheduleInline]


@admin.register(Specialty)
class SpecialtyAdmin(_ReadOnlyCreate):
    list_display = ["name", "tenant", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name"]


@admin.register(Absence)
class AbsenceAdmin(_ReadOnlyCreate):
    list_display = ["mechanic", "start_at", "end_at", "reason"]
    list_select_related = ["mechanic"]
