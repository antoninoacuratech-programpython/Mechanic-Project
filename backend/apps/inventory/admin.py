from django.contrib import admin

from .models import Part, StockMovement


@admin.register(Part)
class PartAdmin(admin.ModelAdmin):
    list_display = [
        "sku",
        "name",
        "quantity",
        "min_stock",
        "average_cost",
        "sale_price",
        "is_active",
    ]
    search_fields = ["sku", "name", "manufacturer_ref"]
    readonly_fields = ["quantity", "average_cost"]

    def has_add_permission(self, request):
        return False


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    """Só leitura: os movimentos são imutáveis (RF-INV-04)."""

    list_display = ["created_at", "part", "movement_type", "quantity", "balance_after"]
    list_filter = ["movement_type"]
    list_select_related = ["part"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
