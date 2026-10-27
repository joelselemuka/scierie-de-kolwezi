from django.contrib import admin
from .models import StockProduit, MouvementStock


@admin.register(StockProduit)
class StockAdmin(admin.ModelAdmin):
    list_display = ("produit", "quantite", "seuil_alerte", "est_bas", "updated_at")


@admin.register(MouvementStock)
class MouvementAdmin(admin.ModelAdmin):
    list_display = ("produit", "type_mouvement", "quantite", "auteur", "created_at")
    list_filter = ("type_mouvement",)
