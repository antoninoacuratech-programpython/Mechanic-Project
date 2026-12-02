from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "role", "is_active")
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("email", "first_name", "last_name", "phone")
    readonly_fields = ("id", "last_login", "created_at", "updated_at", "token_version")
    fieldsets = (
        (None, {"fields": ("id", "email", "password")}),
        ("Dados pessoais", {"fields": ("first_name", "last_name", "phone")}),
        ("Acesso", {"fields": ("role", "is_active", "is_staff", "is_superuser")}),
        ("Registo", {"fields": ("last_login", "created_at", "updated_at", "token_version")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "role", "password1", "password2")}),
    )
    filter_horizontal = ()
