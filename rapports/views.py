from django.shortcuts import render, redirect
from django.db.models import Sum, ExpressionWrapper, DecimalField, F
from django.utils import timezone
from django.utils.timezone import localtime
import datetime, json

from ventes.models import Vente, LigneVente
from finances.models import Depense, EntreeCaisse
from catalogue.models import CategorieVente
from accounts.models import User
from accounts.decorators import admin_required


@admin_required
def rapports_ventes(request):
    return redirect("dashboard_admin")
    hier  = today - datetime.timedelta(days=1)
    nb_jours = int(request.GET.get('periode', 7))

    if nb_jours == 0:
        date_debut = today
        date_fin   = today
    elif nb_jours == 1:
        date_debut = hier
        date_fin   = hier
    else:
        if nb_jours not in (7, 30, 90):
            nb_jours = 7
        date_debut = today - datetime.timedelta(days=nb_jours - 1)
        date_fin   = today

    # Ventes validees
    ventes_qs = Vente.objects.filter(
        statut='validee',
        created_at__date__gte=date_debut,
        created_at__date__lte=date_fin,
    )
    ca_total = ventes_qs.aggregate(t=Sum('montant_total'))['t'] or 0
    nb_ventes = ventes_qs.count()

    # Entrees
    entrees_qs = EntreeCaisse.objects.filter(
        statut='validee',
        date__date__gte=date_debut,
        date__date__lte=date_fin,
    )
    total_entrees = entrees_qs.aggregate(t=Sum('montant'))['t'] or 0
    nb_entrees = entrees_qs.count()

    # Depenses
    depenses_qs = Depense.objects.filter(
        statut='approuvee',
        date__date__gte=date_debut,
        date__date__lte=date_fin,
    )
    total_depenses = depenses_qs.aggregate(t=Sum('montant_total'))['t'] or 0
    nb_depenses = depenses_qs.count()

    solde_net = float(ca_total) + float(total_entrees) - float(total_depenses)

    # Stats vendeurs
    stats_vendeurs = []
    for v in User.objects.filter(role='vendeur', actif=True):
        vv = ventes_qs.filter(vendeur=v)
        total_v = vv.aggregate(t=Sum('montant_total'))['t'] or 0
        nb_v = vv.count()
        total_e = entrees_qs.filter(auteur=v).aggregate(t=Sum('montant'))['t'] or 0
        total_d = depenses_qs.filter(auteur=v).aggregate(t=Sum('montant_total'))['t'] or 0
        nb_b = Vente.objects.filter(vendeur=v, statut='brouillon', created_at__date__gte=date_debut).count()
        stats_vendeurs.append({
            'nom': v.get_full_name() or v.username,
            'nb_validees': nb_v,
            'montant': total_v,
            'montant_moyen': float(total_v) / nb_v if nb_v else 0,
            'nb_brouillons': nb_b,
            'total_entrees': total_e,
            'total_depenses': total_d,
        })

    # Stats categories avec nb de lignes
    stats_categories = []
    for code, label in CategorieVente.choices:
        lignes_qs = LigneVente.objects.filter(
            produit__categorie=code,
            vente__statut='validee',
            vente__created_at__date__gte=date_debut,
            vente__created_at__date__lte=date_fin,
        )
        total_cat = lignes_qs.aggregate(
            s=Sum(ExpressionWrapper(F('quantite') * F('prix_unitaire'), output_field=DecimalField()))
        )['s'] or 0
        nb_l = lignes_qs.count()
        if total_cat > 0 or nb_l > 0:
            pct = float(total_cat) / float(ca_total) * 100 if ca_total else 0
            stats_categories.append({'nom': label, 'nb_lignes': nb_l, 'total': total_cat, 'pct': pct})
    stats_categories.sort(key=lambda x: float(x['total']), reverse=True)

    # Bar chart evolution quotidienne (pure CSS bars)
    nb_pts = min(nb_jours, 7)
    daily_bars = []
    max_m = 1.0
    for i in range(nb_pts - 1, -1, -1):
        d = today - datetime.timedelta(days=i)
        m = Vente.objects.filter(statut='validee', created_at__date=d).aggregate(s=Sum('montant_total'))['s'] or 0
        m_val = float(m)
        if m_val > max_m:
            max_m = m_val
        daily_bars.append({'date_obj': d, 'date_label': d.strftime('%d %b.'), 'montant': m_val})

    for b in daily_bars:
        b['height_pct'] = max(int((b['montant'] / max_m) * 160), 4) if max_m > 0 else 4

    nb_clients = Vente.objects.filter(
        statut='validee', created_at__date__gte=date_debut, created_at__date__lte=date_fin
    ).values('client').distinct().count()
    montant_moyen = float(ca_total) / nb_ventes if nb_ventes else 0
    nb_lignes_total = LigneVente.objects.filter(
        vente__statut='validee', vente__created_at__date__gte=date_debut, vente__created_at__date__lte=date_fin
    ).count()

    # Enrich stats_vendeurs with pct_total
    for v in stats_vendeurs:
        v['pct_total'] = float(v['montant']) / float(ca_total) * 100 if ca_total else 0

    ctx = {
        'periode': nb_jours,
        'periode_debut': date_debut,
        'periode_fin': date_fin,
        'ca_total': ca_total,
        'nb_ventes': nb_ventes,
        'nb_clients': nb_clients,
        'montant_moyen': montant_moyen,
        'nb_lignes_total': nb_lignes_total,
        'total_entrees': total_entrees,
        'nb_entrees': nb_entrees,
        'total_depenses': total_depenses,
        'nb_depenses': nb_depenses,
        'solde_net': solde_net,
        'daily_bars': daily_bars,
        'stats_vendeurs': stats_vendeurs,
        'stats_categories': stats_categories,
        'all_vendeurs': User.objects.filter(role='vendeur'),
    }
    return render(request, 'rapports/rapports_ventes.html', ctx)


@admin_required
def rapport_imprimable(request):
    """
    Vue d'impression officielle du rapport d'activité de la scierie.
    Dédié à l'impression propre (A4 / PDF) : aucun élément web parasite,
    mise en page comptable avec en-tête d'entreprise, tableaux financiers,
    détails des ventes et zones de signature.
    """
    from accounts.models import ConfigurationEntreprise
    today = localtime(timezone.now()).date()
    hier  = today - datetime.timedelta(days=1)
    
    periode_raw = request.GET.get('periode', '7')
    try:
        nb_jours = int(periode_raw)
    except ValueError:
        nb_jours = 7

    if nb_jours == 0:
        date_debut = today
        date_fin   = today
        periode_label = f"Aujourd'hui ({today.strftime('%d/%m/%Y')})"
    elif nb_jours == 1:
        date_debut = hier
        date_fin   = hier
        periode_label = f"Hier ({hier.strftime('%d/%m/%Y')})"
    else:
        if nb_jours not in (7, 14, 30, 90, 365):
            nb_jours = 7
        date_debut = today - datetime.timedelta(days=nb_jours - 1)
        date_fin   = today
        periode_label = f"Période de {nb_jours} jours (du {date_debut.strftime('%d/%m/%Y')} au {date_fin.strftime('%d/%m/%Y')})"

    # Ventes validées
    ventes_qs = Vente.objects.filter(
        statut='validee',
        created_at__date__gte=date_debut,
        created_at__date__lte=date_fin,
    ).select_related('client', 'vendeur').order_by('-created_at')

    ca_total = ventes_qs.aggregate(t=Sum('montant_total'))['t'] or 0
    nb_ventes = ventes_qs.count()
    montant_moyen = float(ca_total) / nb_ventes if nb_ventes else 0

    # Entrées
    entrees_qs = EntreeCaisse.objects.filter(
        statut='validee',
        date__date__gte=date_debut,
        date__date__lte=date_fin,
    )
    total_entrees = entrees_qs.aggregate(t=Sum('montant'))['t'] or 0
    nb_entrees = entrees_qs.count()

    # Dépenses
    depenses_qs = Depense.objects.filter(
        statut='approuvee',
        date__date__gte=date_debut,
        date__date__lte=date_fin,
    )
    total_depenses = depenses_qs.aggregate(t=Sum('montant_total'))['t'] or 0
    nb_depenses = depenses_qs.count()

    solde_net = float(ca_total) + float(total_entrees) - float(total_depenses)

    # Répartition par catégorie
    stats_categories = []
    for code, label in CategorieVente.choices:
        lignes_qs = LigneVente.objects.filter(
            produit__categorie=code,
            vente__statut='validee',
            vente__created_at__date__gte=date_debut,
            vente__created_at__date__lte=date_fin,
        )
        total_cat = lignes_qs.aggregate(
            s=Sum(ExpressionWrapper(F('quantite') * F('prix_unitaire'), output_field=DecimalField()))
        )['s'] or 0
        nb_l = lignes_qs.count()
        if total_cat > 0 or nb_l > 0:
            pct = float(total_cat) / float(ca_total) * 100 if ca_total else 0
            stats_categories.append({'nom': label, 'nb_lignes': nb_l, 'total': total_cat, 'pct': pct})
    stats_categories.sort(key=lambda x: float(x['total']), reverse=True)

    # Vendeurs
    stats_vendeurs = []
    for v in User.objects.filter(role='vendeur', actif=True):
        vv = ventes_qs.filter(vendeur=v)
        total_v = vv.aggregate(t=Sum('montant_total'))['t'] or 0
        nb_v = vv.count()
        total_e = entrees_qs.filter(auteur=v).aggregate(t=Sum('montant'))['t'] or 0
        total_d = depenses_qs.filter(auteur=v).aggregate(t=Sum('montant_total'))['t'] or 0
        stats_vendeurs.append({
            'nom': v.get_full_name() or v.username,
            'nb_validees': nb_v,
            'montant': total_v,
            'montant_moyen': float(total_v) / nb_v if nb_v else 0,
            'pct_total': float(total_v) / float(ca_total) * 100 if ca_total else 0,
            'total_entrees': total_e,
            'total_depenses': total_d,
        })

    config_entreprise = ConfigurationEntreprise.get()
    auto_print = request.GET.get('auto_print', '0') == '1'

    ctx = {
        'config_entreprise': config_entreprise,
        'periode_label': periode_label,
        'date_debut': date_debut,
        'date_fin': date_fin,
        'nb_jours': nb_jours,
        'ca_total': ca_total,
        'nb_ventes': nb_ventes,
        'montant_moyen': montant_moyen,
        'total_entrees': total_entrees,
        'nb_entrees': nb_entrees,
        'total_depenses': total_depenses,
        'nb_depenses': nb_depenses,
        'solde_net': solde_net,
        'stats_categories': stats_categories,
        'stats_vendeurs': stats_vendeurs,
        'ventes_liste': ventes_qs[:100],
        'auto_print': auto_print,
        'date_generation': timezone.now(),
    }
    return render(request, 'rapports/rapport_imprimable.html', ctx)

