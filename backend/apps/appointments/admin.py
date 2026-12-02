from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    """Consulta para suporte; criação e mudanças de estado são feitas pela API."""

    list_display = ["start_at", "vehicle", "customer", "workshop", "assigned_mechanic", "status"]
    list_filter = ["status"]
    search_fields = ["vehicle__plate", "customer__name", "service"]
    list_select_related = ["vehicle", "customer", "workshop", "assigned_mechanic"]
    date_hierarchy = "start_at"

    def has_add_permission(self, request):
        return False
