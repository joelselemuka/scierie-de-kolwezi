from django.db.models import Sum, Count, F, DecimalField, ExpressionWrapper
from django.utils import timezone
import datetime
from .models import Vente, LigneVente
from catalogue.models import CategorieVente


def stats_dashboard_admin(today=None):
    """Retourne les stats pour le tableau de bord admin."""
    if today is None:
        today = timezone.now().date()

    # Période : semaine courante (lundi -> dimanche)
    debut_semaine = today - datetime.timedelta(days=today.weekday())
    fin_semaine = debut_semaine + datetime.timedelta(days=6)

    ventes_periode = Vente.objects.filter(
        statut=Vente.Statut.VALIDEE,
        validee_at__date__range=[debut_semaine, fin_semaine]
    )

    montant_total = ventes_periode.aggregate(t=Sum("montant_total"))["t"] or 0
    nb_ventes = ventes_periode.count()

    # Activité des vendeurs
    from accounts.models import User
    vendeurs_stats = []
    for vendeur in User.objects.filter(role="vendeur", actif=True):
        v = ventes_periode.filter(vendeur=vendeur)
        brouillons = Vente.objects.filter(
            vendeur=vendeur, statut=Vente.Statut.BROUILLON,
            created_at__date__range=[debut_semaine, fin_semaine]
        ).count()
        annulees = Vente.objects.filter(
            vendeur=vendeur, statut=Vente.Statut.ANNULEE,
            created_at__date__range=[debut_semaine, fin_semaine]
        ).count()
        vendeurs_stats.append({
            "vendeur": vendeur,
            "nb_validees": v.count(),
            "montant": v.aggregate(t=Sum("montant_total"))["t"] or 0,
            "nb_brouillons": brouillons,
            "nb_annulees": annulees,
        })

    # Montant par catégorie
    lignes_periode = LigneVente.objects.filter(
        vente__in=ventes_periode
    ).values("produit__categorie").annotate(
        total=Sum(ExpressionWrapper(F("quantite") * F("prix_unitaire"), output_field=DecimalField()))
    ).order_by("-total")

    cat_map = dict(CategorieVente.choices)
    montant_categories = [
        {"categorie": cat_map.get(l["produit__categorie"], l["produit__categorie"]), "total": l["total"]}
        for l in lignes_periode
    ]

    # Dernières ventes
    dernieres_ventes = ventes_periode.select_related("client", "vendeur").order_by("-validee_at")[:5]

    # Montant moyen
    montant_moyen = (montant_total / nb_ventes) if nb_ventes > 0 else 0

    # Nb vendeurs actifs
    vendeurs_actifs = [v for v in vendeurs_stats if v["nb_validees"] > 0]

    return {
        "periode_debut": debut_semaine,
        "periode_fin": fin_semaine,
        "montant_total": montant_total,
        "nb_ventes": nb_ventes,
        "montant_moyen": montant_moyen,
        "vendeurs_stats": vendeurs_stats,
        "nb_vendeurs_actifs": len(vendeurs_actifs),
        "montant_categories": montant_categories,
        "dernieres_ventes": dernieres_ventes,
        "montant_total_global": montant_total,
    }
