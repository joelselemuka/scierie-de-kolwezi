from django.contrib import admin
from .models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("nom", "profil_tarifaire", "telephone", "actif")
    list_filter = ("profil_tarifaire", "actif")
    search_fields = ("nom", "telephone", "email")
