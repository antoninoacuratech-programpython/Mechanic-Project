from django.contrib import admin

from .models import Diagnostic, InspectionTemplate


@admin.register(Diagnostic)
class DiagnosticAdmin(admin.ModelAdmin):
    """Consulta para suporte; criação e alterações são feitas pela API."""

    list_display = ["created_at", "vehicle", "customer", "workshop", "performed_by", "status"]
    list_filter = ["status"]
    search_fields = ["vehicle__plate", "customer__name"]
    list_select_related = ["vehicle", "customer", "workshop", "performed_by"]

    def has_add_permission(self, request):
        return False


@admin.register(InspectionTemplate)
class InspectionTemplateAdmin(admin.ModelAdmin):
    list_display = ["name", "tenant", "is_active"]

    def has_add_permission(self, request):
        return False
