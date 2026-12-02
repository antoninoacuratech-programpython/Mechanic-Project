from django.contrib import admin

from .models import MileageReading, Vehicle, VehicleOwnership


class OwnershipInline(admin.TabularInline):
    model = VehicleOwnership
    extra = 0
    readonly_fields = ("tenant", "customer", "start_date", "end_date")
    can_delete = False


class MileageInline(admin.TabularInline):
    model = MileageReading
    extra = 0
    readonly_fields = ("tenant", "value", "source", "override_reason", "recorded_by", "created_at")
    can_delete = False


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("plate", "make", "model", "customer", "tenant", "is_active")
    list_filter = ("fuel_type", "is_active")
    search_fields = ("plate", "plate_normalized", "vin", "make", "model", "customer__name")
    list_select_related = ("customer", "tenant")
    readonly_fields = ("tenant", "customer", "plate_normalized", "current_mileage", "created_at")
    inlines = [OwnershipInline, MileageInline]

    def has_add_permission(self, request) -> bool:
        return False
