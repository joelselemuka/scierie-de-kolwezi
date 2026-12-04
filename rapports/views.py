from decimal import Decimal
import datetime

from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.shortcuts import render
from django.utils import timezone
from django.utils.timezone import localtime

from accounts.decorators import admin_required
from accounts.models import ConfigurationEntreprise, User
from catalogue.models import CategorieVente
from finances.models import Depense, EntreeCaisse
from ventes.models import LigneVente, Vente


def _to_usd(amount, taux):
    """Convertit un montant en CDF vers USD selon le taux configuré."""
    taux_val = float(taux or 0)
    if taux_val <= 0:
        return 0.0
    return round(float(amount or 0) / taux_val, 2)


def _build_rapport_context(request):
    """Construit le contexte partagé du rapport administratif (écran et impression A4)."""
    config_entreprise = ConfigurationEntreprise.get()
    taux_change = float(getattr(config_entreprise, "taux_change", 2850) or 2850)
    if taux_change <= 0:
        taux_change = 2850.0

    today = localtime(timezone.now()).date()
    hier = today - datetime.timedelta(days=1)

    periode_raw = request.GET.get("periode", "7")
    try:
        nb_jours = int(periode_raw)
    except (TypeError, ValueError):
        nb_jours = 7

    if nb_jours == 0:
        date_debut = today
        date_fin = today
        periode_label = f"Aujourd'hui ({today.strftime('%d/%m/%Y')})"
    elif nb_jours == 1:
        date_debut = hier
        date_fin = hier
        periode_label = f"Hier ({hier.strftime('%d/%m/%Y')})"
    else:
        if nb_jours not in (7, 14, 30, 90, 365):
            nb_jours = 7
        date_debut = today - datetime.timedelta(days=nb_jours - 1)
        date_fin = today
        periode_label = (
            f"Période de {nb_jours} jours "
            f"(du {date_debut.strftime('%d/%m/%Y')} au {date_fin.strftime('%d/%m/%Y')})"
        )

    ventes_qs = (
        Vente.objects.filter(
            statut="validee",
            created_at__date__gte=date_debut,
            created_at__date__lte=date_fin,
        )
        .select_related("client", "vendeur")
        .order_by("-created_at")
    )

    ca_total = float(ventes_qs.aggregate(t=Sum("montant_total"))["t"] or 0)
    nb_ventes = ventes_qs.count()
    montant_moyen = ca_total / nb_ventes if nb_ventes else 0.0

    entrees_qs = EntreeCaisse.objects.filter(
        statut="validee",
        date__date__gte=date_debut,
        date__date__lte=date_fin,
    )
    total_entrees = float(entrees_qs.aggregate(t=Sum("montant"))["t"] or 0)
    nb_entrees = entrees_qs.count()

    depenses_qs = Depense.objects.filter(
        statut="approuvee",
        date__date__gte=date_debut,
        date__date__lte=date_fin,
    )
    total_depenses = float(depenses_qs.aggregate(t=Sum("montant_total"))["t"] or 0)
    nb_depenses = depenses_qs.count()

    solde_net = ca_total + total_entrees - total_depenses

    stats_categories = []
    for code, label in CategorieVente.choices:
        lignes_qs = LigneVente.objects.filter(
            produit__categorie=code,
            vente__statut="validee",
            vente__created_at__date__gte=date_debut,
            vente__created_at__date__lte=date_fin,
        )
        total_cat = float(
            lignes_qs.aggregate(
                s=Sum(
                    ExpressionWrapper(
                        F("quantite") * F("prix_unitaire"),
                        output_field=DecimalField(),
                    )
                )
            )["s"]
            or 0
        )
        nb_l = lignes_qs.count()
        if total_cat > 0 or nb_l > 0:
            pct = total_cat / ca_total * 100 if ca_total else 0.0
            stats_categories.append(
                {
                    "nom": label,
                    "nb_lignes": nb_l,
                    "total": total_cat,
                    "total_usd": _to_usd(total_cat, taux_change),
                    "pct": pct,
                }
            )
    stats_categories.sort(key=lambda x: x["total"], reverse=True)

    stats_vendeurs = []
    for v in User.objects.filter(role="vendeur", actif=True).order_by("first_name", "username"):
        vv = ventes_qs.filter(vendeur=v)
        total_v = float(vv.aggregate(t=Sum("montant_total"))["t"] or 0)
        nb_v = vv.count()
        total_e = float(entrees_qs.filter(auteur=v).aggregate(t=Sum("montant"))["t"] or 0)
        total_d = float(depenses_qs.filter(auteur=v).aggregate(t=Sum("montant_total"))["t"] or 0)
        stats_vendeurs.append(
            {
                "nom": v.get_full_name() or v.username,
                "nb_validees": nb_v,
                "montant": total_v,
                "montant_usd": _to_usd(total_v, taux_change),
                "montant_moyen": total_v / nb_v if nb_v else 0.0,
                "pct_total": total_v / ca_total * 100 if ca_total else 0.0,
                "total_entrees": total_e,
                "total_depenses": total_d,
            }
        )

    ventes_liste = []
    for v in ventes_qs[:100]:
        v.montant_usd = _to_usd(Decimal(v.montant_total or 0), taux_change)
        ventes_liste.append(v)

    return {
        "config_entreprise": config_entreprise,
        "taux_change": taux_change,
        "periode": nb_jours,
        "nb_jours": nb_jours,
        "periode_label": periode_label,
        "date_debut": date_debut,
        "date_fin": date_fin,
        "periode_debut": date_debut,
        "periode_fin": date_fin,
        "ca_total": ca_total,
        "ca_total_usd": _to_usd(ca_total, taux_change),
        "nb_ventes": nb_ventes,
        "montant_moyen": montant_moyen,
        "montant_moyen_usd": _to_usd(montant_moyen, taux_change),
        "total_entrees": total_entrees,
        "total_entrees_usd": _to_usd(total_entrees, taux_change),
        "nb_entrees": nb_entrees,
        "total_depenses": total_depenses,
        "total_depenses_usd": _to_usd(total_depenses, taux_change),
        "nb_depenses": nb_depenses,
        "solde_net": solde_net,
        "solde_net_usd": _to_usd(solde_net, taux_change),
        "stats_categories": stats_categories,
        "stats_vendeurs": stats_vendeurs,
        "ventes_liste": ventes_liste,
        "date_generation": timezone.now(),
    }


@admin_required
def rapports_ventes(request):
    """Rapport administratif des ventes (présentation document sans cartes)."""
    ctx = _build_rapport_context(request)
    return render(request, "rapports/rapports_ventes.html", ctx)


@admin_required
def rapport_imprimable(request):
    """Version impression officielle A4 / PDF du rapport d'activité administratif."""
    ctx = _build_rapport_context(request)
    ctx["auto_print"] = request.GET.get("auto_print", "0") == "1"
    return render(request, "rapports/rapport_imprimable.html", ctx)
