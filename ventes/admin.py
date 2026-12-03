from django.contrib import admin
from .models import Vente, LigneVente, ClotureJournaliere


class LigneVenteInline(admin.TabularInline):
    model = LigneVente
    extra = 0
    readonly_fields = ["montant"]


@admin.register(Vente)
class VenteAdmin(admin.ModelAdmin):
    list_display = ("reference", "client", "vendeur", "statut", "montant_total", "created_at")
    list_filter = ("statut", "vendeur")
    search_fields = ("reference", "client__nom")
    inlines = [LigneVenteInline]
    readonly_fields = ["reference", "montant_total"]


@admin.register(ClotureJournaliere)
class ClotureJournaliereAdmin(admin.ModelAdmin):
    list_display = ("date", "vendeur", "nb_ventes", "solde_theorique", "montant_compte", "ecart", "validee_par_admin")
    list_filter = ("date", "validee_par_admin", "vendeur")
