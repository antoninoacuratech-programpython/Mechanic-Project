from django.contrib import admin

from .models import Tenant, TenantSettings


class TenantSettingsInline(admin.StackedInline):
    model = TenantSettings
    can_delete = False


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ("trade_name", "legal_name", "nif", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("trade_name", "legal_name", "nif", "slug")
    readonly_fields = ("id", "slug", "created_at", "updated_at")
    inlines = [TenantSettingsInline]
