from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Sciellerie", {"fields": ("role", "telephone", "actif")}),
    )
    list_display = ("username", "get_full_name", "role", "actif", "last_login")
    list_filter = ("role", "actif")
