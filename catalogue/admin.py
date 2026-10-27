from django.contrib import admin
from .models import Produit, Tarif


class TarifInline(admin.TabularInline):
    model = Tarif
    extra = 0


@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ("nom", "categorie", "unite", "actif")
    list_filter = ("categorie", "actif")
    inlines = [TarifInline]
