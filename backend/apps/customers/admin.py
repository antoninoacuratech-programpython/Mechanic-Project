from django.contrib import admin

from .models import Customer, CustomerContact


class ContactInline(admin.TabularInline):
    model = CustomerContact
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    """Só consulta/correcção; a criação faz-se pela API."""

    list_display = ("name", "phone", "nif", "is_active")
    list_filter = ("customer_type", "is_active")
    search_fields = ("name", "phone", "nif", "email")
    readonly_fields = ("created_by", "created_at", "updated_at")
    inlines = [ContactInline]

    def has_add_permission(self, request) -> bool:
        return False
