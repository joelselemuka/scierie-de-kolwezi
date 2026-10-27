from django.contrib import admin
from .models import Depense, LigneDepense, EntreeCaisse, EcheanceRecurrente


class LigneDepenseInline(admin.TabularInline):
    model = LigneDepense
    extra = 0


@admin.register(Depense)
class DepenseAdmin(admin.ModelAdmin):
    list_display = ("reference", "auteur", "type_depense", "montant_total", "statut", "date")
    list_filter = ("statut",)
    inlines = [LigneDepenseInline]


@admin.register(EntreeCaisse)
class EntreeAdmin(admin.ModelAdmin):
    list_display = ("motif", "montant", "auteur", "validee", "date")
    list_filter = ("motif", "validee")


@admin.register(EcheanceRecurrente)
class EcheanceAdmin(admin.ModelAdmin):
    list_display = ("libelle", "montant", "cycle", "prochaine_echeance", "actif")
    list_filter = ("cycle", "actif")
