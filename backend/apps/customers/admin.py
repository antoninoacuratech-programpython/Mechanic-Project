from django.contrib import admin

from .models import Customer, CustomerContact


class ContactInline(admin.TabularInline):
    model = CustomerContact
    extra = 0
    readonly_fields = ("tenant",)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    """Só consulta/correcção; a criação faz-se pela API (empresa atribuída pelo servidor)."""

    list_display = ("name", "tenant", "phone", "nif", "is_active")
    list_filter = ("customer_type", "is_active")
    search_fields = ("name", "phone", "nif", "email")
    list_select_related = ("tenant",)
    readonly_fields = ("tenant", "created_by", "created_at", "updated_at")
    inlines = [ContactInline]

    def has_add_permission(self, request) -> bool:
        return False
