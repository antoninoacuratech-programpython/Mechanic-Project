from django.contrib import admin

from .models import Quote, ServiceCatalogItem, ServiceOrder


class _ApiOnly(admin.ModelAdmin):
    """Consulta para suporte; criação e mudanças de estado são feitas pela API."""

    def has_add_permission(self, request):
        return False


@admin.register(ServiceOrder)
class ServiceOrderAdmin(_ApiOnly):
    list_display = ["number", "vehicle", "customer", "workshop", "status", "total"]
    list_filter = ["status"]
    search_fields = ["number", "vehicle__plate", "customer__name"]
    list_select_related = ["vehicle", "customer", "workshop"]


@admin.register(Quote)
class QuoteAdmin(_ApiOnly):
    list_display = ["number", "revision", "vehicle", "customer", "status", "total"]
    list_filter = ["status"]
    search_fields = ["number", "vehicle__plate", "customer__name"]
    list_select_related = ["vehicle", "customer"]


@admin.register(ServiceCatalogItem)
class CatalogItemAdmin(_ApiOnly):
    list_display = ["name", "code", "tenant", "default_price", "is_active"]
    search_fields = ["name", "code"]
