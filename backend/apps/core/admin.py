from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Só de leitura (RF-AUD-03)."""

    list_display = ("created_at", "action", "actor_email", "tenant_id", "entity_type", "ip_address")
    list_filter = ("action",)
    search_fields = ("actor_email", "entity_id", "request_id", "action")
    date_hierarchy = "created_at"

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False
