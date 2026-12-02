from django.contrib import admin

from .models import Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "monthly_price", "max_workshops", "max_users", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "code")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("tenant", "plan", "status", "trial_ends_at", "current_period_end")
    list_filter = ("status", "plan")
    search_fields = ("tenant__trade_name", "tenant__nif")
    list_select_related = ("tenant", "plan")
    # Alterações de estado passam pelos services (estado da empresa sincronizado).
    readonly_fields = ("tenant", "status", "created_at", "updated_at")

    def has_add_permission(self, request) -> bool:
        return False
