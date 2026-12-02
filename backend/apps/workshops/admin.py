from django.contrib import admin

from .models import Workshop, WorkshopAccess


@admin.register(Workshop)
class WorkshopAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "tenant", "is_headquarters", "is_active")
    list_filter = ("is_active", "is_headquarters")
    search_fields = ("name", "code", "tenant__trade_name")
    list_select_related = ("tenant",)
    readonly_fields = ("tenant", "created_at", "updated_at")

    def has_add_permission(self, request) -> bool:
        # Criação apenas pela API/services (empresa atribuída pelo servidor).
        return False


@admin.register(WorkshopAccess)
class WorkshopAccessAdmin(admin.ModelAdmin):
    list_display = ("membership", "workshop", "tenant")
    list_select_related = ("membership__user", "workshop", "tenant")
    readonly_fields = ("tenant", "membership", "workshop", "created_at")

    def has_add_permission(self, request) -> bool:
        return False
