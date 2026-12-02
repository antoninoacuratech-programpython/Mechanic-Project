from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import Membership, User


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    fields = ("tenant", "role", "all_workshops", "is_active")
    # `tenant` não é editável no modelo (atribuído pelo servidor); aqui é só leitura.
    readonly_fields = ("tenant",)
    can_delete = False

    def has_add_permission(self, request, obj=None) -> bool:
        # Vínculos criam-se pelos services (regras ADR-0005), não pelo admin.
        return False


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "is_active", "is_platform_admin")
    list_filter = ("is_active", "is_platform_admin", "is_staff")
    search_fields = ("email", "first_name", "last_name", "phone")
    readonly_fields = ("id", "last_login", "created_at", "updated_at", "token_version")
    fieldsets = (
        (None, {"fields": ("id", "email", "password")}),
        ("Dados pessoais", {"fields": ("first_name", "last_name", "phone")}),
        (
            "Acesso",
            {"fields": ("is_active", "is_platform_admin", "is_staff", "is_superuser")},
        ),
        ("Registo", {"fields": ("last_login", "created_at", "updated_at", "token_version")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),)
    filter_horizontal = ()
    inlines = [MembershipInline]


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "tenant", "role", "all_workshops", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("user__email", "tenant__trade_name")
    list_select_related = ("user", "tenant")
    readonly_fields = ("tenant", "user", "created_at", "updated_at")

    def has_add_permission(self, request) -> bool:
        return False
