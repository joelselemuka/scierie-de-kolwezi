from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum, Count, F, ExpressionWrapper, DecimalField, Q
from django.http import JsonResponse
from django.template.loader import render_to_string
import datetime
import json

from .models import Vente, LigneVente, ClotureJournaliere
from catalogue.models import Produit, Tarif, CategorieVente
from clients.models import Client
from accounts.decorators import admin_required, vendeur_required


@admin_required
def dashboard_admin(request):
    today = timezone.now().date()
    date_debut = today - datetime.timedelta(days=6)
    date_fin = today

    ventes_periode = Vente.objects.filter(
        statut="validee", validee_at__date__gte=date_debut, validee_at__date__lte=date_fin
    )
    ca_total = ventes_periode.aggregate(t=Sum("montant_total"))["t"] or 0
    nb_validees = ventes_periode.count()
    nb_total = Vente.objects.count()
    montant_moyen = (ca_total / nb_validees) if nb_validees > 0 else 0

    from accounts.models import User
    vendeurs_actifs = User.objects.filter(
        role="vendeur", ventes__statut="validee",
        ventes__validee_at__date__gte=date_debut
    ).distinct()

    vendeurs_stats = (
        Vente.objects.filter(validee_at__date__gte=date_debut)
        .values("vendeur__first_name", "vendeur__last_name")
        .annotate(
            nb_validees=Count("id", filter=Q(statut="validee")),
            ca=Sum("montant_total", filter=Q(statut="validee")),
            nb_brouillons=Count("id", filter=Q(statut="brouillon")),
            nb_annulees=Count("id", filter=Q(statut="annulee")),
        )
    )

    cat_data = (
        LigneVente.objects.filter(
            vente__statut="validee", vente__validee_at__date__gte=date_debut
        )
        .values("produit__categorie")
        .annotate(
            total=Sum(
                ExpressionWrapper(F("quantite") * F("prix_unitaire"), output_field=DecimalField())
            )
        )
        .order_by("-total")
    )

    ca_par_categorie = []
    for c in cat_data:
        label = dict(CategorieVente.choices).get(c["produit__categorie"], c["produit__categorie"])
        pct = int((float(c["total"]) / float(ca_total) * 100) if ca_total > 0 else 0)
        ca_par_categorie.append({"label": label, "total": c["total"], "pct": pct})

    days = [(date_debut + datetime.timedelta(days=i)) for i in range(7)]
    chart_labels = [d.strftime("%d/%m") for d in days]
    chart_values = []
    for d in days:
        v = Vente.objects.filter(statut="validee", validee_at__date=d).aggregate(
            t=Sum("montant_total")
        )["t"] or 0
        chart_values.append(float(v))

    nb_users = User.objects.filter(is_active=True).count()
    nb_admins = User.objects.filter(role="admin").count()

    ctx = {
        "date_debut": date_debut,
        "date_fin": date_fin,
        "dernieres_ventes": Vente.objects.filter(statut="validee").select_related("client", "vendeur")[:5],
        "stats": {
            "ca_total": ca_total,
            "nb_ventes_validees": nb_validees,
            "nb_total_ventes": nb_total,
            "montant_moyen": montant_moyen,
            "nb_vendeurs": vendeurs_actifs.count(),
            "vendeurs_actifs": vendeurs_actifs,
            "vendeurs_stats": vendeurs_stats,
            "ca_par_categorie": ca_par_categorie,
            "nb_categories": len(ca_par_categorie),
            "nb_users": nb_users,
            "nb_admins": nb_admins,
        },
        "chart_ca_json": json.dumps({"labels": chart_labels, "values": chart_values}),
        "chart_cat_json": json.dumps({
            "labels": [c["label"] for c in ca_par_categorie],
            "values": [float(c["total"]) for c in ca_par_categorie],
        }),
    }
    return render(request, "ventes/dashboard_admin.html", ctx)


@vendeur_required
def dashboard_vendeur(request):
    return redirect("nouvelle_vente")


@vendeur_required
def nouvelle_vente(request):
    today = timezone.now().date()
    user = request.user

    from finances.models import EntreeCaisse, Depense
    ventes_today_amount = (
        Vente.objects.filter(vendeur=user, statut="validee", validee_at__date=today)
        .aggregate(t=Sum("montant_total"))["t"] or 0
    )
    ventes_today_count = Vente.objects.filter(
        vendeur=user, statut="validee", validee_at__date=today
    ).count()
    entrees_today_amount = (
        EntreeCaisse.objects.filter(auteur=user, statut="validee", date__date=today)
        .aggregate(t=Sum("montant"))["t"] or 0
    )
    depenses_today_amount = (
        Depense.objects.filter(auteur=user, statut="approuvee", approuvee_at__date=today)
        .aggregate(t=Sum("montant_total"))["t"] or 0
    )
    solde_today = ventes_today_amount + entrees_today_amount - depenses_today_amount

    brouillon = Vente.objects.filter(vendeur=user, statut="brouillon").order_by("-updated_at").first()
    clients = Client.objects.filter(actif=True).order_by("nom")
    produits = Produit.objects.filter(actif=True).prefetch_related("tarifs").order_by("categorie", "ordre", "nom")

    tarifs_data = {}
    for p in produits:
        for t in p.tarifs.all():
            key = f"{p.id}_{t.profil_tarifaire}"
            tarifs_data[key] = float(t.prix_unitaire)

    # Produits groupés par catégorie pour le JS
    produits_par_cat = {}
    for p in produits:
        cat = p.categorie
        if cat not in produits_par_cat:
            produits_par_cat[cat] = []
        produits_par_cat[cat].append({
            "pk": str(p.id),
            "nom": p.nom,
            "unite": p.get_unite_display(),
            "categorie": cat,
        })

    cloture_aujourdhui = ClotureJournaliere.objects.filter(vendeur=user, date=today).first()
    from accounts.models import ConfigurationEntreprise
    config_ent = ConfigurationEntreprise.get()
    taux_change_val = float(getattr(config_ent, "taux_change", 2850) or 2850)
    if taux_change_val <= 0:
        taux_change_val = 2850.0

    clients_data = [
        {
            "pk": str(c.pk),
            "nom": c.nom,
            "tel": c.telephone or "",
            "profil": c.profil_tarifaire,
            "profilLabel": c.get_profil_tarifaire_display(),
        }
        for c in clients
    ]
    pos_init_data = {
        "produits": produits_par_cat,
        "tarifs": tarifs_data,
        "clients": clients_data,
        "taux_change": taux_change_val,
        "entrees_today_amount": float(entrees_today_amount or 0),
        "solde_today": float(solde_today or 0),
        "urls": {
            "client_creer": reverse("client_creer_htmx"),
            "entree_creer": reverse("entree_creer"),
            "vente_valider": reverse("vente_valider"),
        },
    }

    ctx = {
        "clients": clients,
        "produits": produits,
        "pos_init_data": pos_init_data,
        "produits_json": json.dumps(produits_par_cat),
        "tarifs_json": json.dumps(tarifs_data),
        "ventes_today_amount": ventes_today_amount,
        "ventes_today_count": ventes_today_count,
        "entrees_today_amount": entrees_today_amount,
        "depenses_today_amount": depenses_today_amount,
        "solde_today": solde_today,
        "categories": CategorieVente.choices,
        "cloture_aujourdhui": cloture_aujourdhui,
        "taux_change": taux_change_val,
        "taux_change_js": json.dumps(taux_change_val),
    }
    return render(request, "ventes/nouvelle_vente.html", ctx)



@login_required
def api_tarifs_client(request):
    client_id = request.GET.get("client_id")
    profil = "detail"
    if client_id:
        try:
            client = Client.objects.get(pk=client_id)
            profil = client.profil_tarifaire
        except Client.DoesNotExist:
            pass

    produits = Produit.objects.filter(actif=True).prefetch_related("tarifs")
    data = {"profil": profil, "tarifs": {}}
    for p in produits:
        t = p.tarifs.filter(profil_tarifaire=profil, actif=True).first()
        if t:
            data["tarifs"][str(p.id)] = float(t.prix_unitaire)
    return JsonResponse(data)


@vendeur_required
def vente_valider(request):
    if request.method == "POST":
        # Accepter client OU client_id (compatibilité deux formats)
        client_id = request.POST.get("client") or request.POST.get("client_id")
        profil = request.POST.get("profil") or request.POST.get("profil_tarifaire") or "detail"
        note = request.POST.get("note", "")
        is_brouillon = request.POST.get("action") == "brouillon"
        brouillon_id = request.POST.get("brouillon_id", "")

        if not is_brouillon and ClotureJournaliere.objects.filter(
            vendeur=request.user, date=timezone.now().date()
        ).exists():
            msg = "Votre caisse d'aujourd'hui est déjà clôturée. Demandez à l'administrateur pour rouvrir la journée."
            if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("ajax") == "1":
                return JsonResponse({"success": False, "error": msg}, status=400)
            messages.error(request, msg)
            return redirect("cloture_journaliere")

        try:
            client = Client.objects.get(pk=int(client_id))
        except (Client.DoesNotExist, TypeError, ValueError):
            msg = "Sélectionnez un client valide avant de soumettre."
            if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("ajax") == "1":
                return JsonResponse({"success": False, "error": msg}, status=400)
            messages.error(request, msg)
            return redirect("nouvelle_vente")

        # ── Lire le panier JSON (nouveau POS) OU les listes classiques
        produit_ids, quantites, prix_list = [], [], []
        panier_json = request.POST.get("panier", "")
        if panier_json:
            try:
                lignes_panier = json.loads(panier_json)
                for ligne in lignes_panier:
                    pk_val = ligne.get("produit_pk") or ligne.get("pk")
                    if not pk_val:
                        cat_val = ligne.get("cat") or ligne.get("categorie")
                        if cat_val:
                            p_fallback = Produit.objects.filter(categorie=cat_val, actif=True).first()
                            if p_fallback:
                                pk_val = p_fallback.id
                    if pk_val:
                        produit_ids.append(str(pk_val))
                        quantites.append(str(ligne.get("qte", 1)))
                        prix_list.append(str(ligne.get("prix", 0)))
            except (json.JSONDecodeError, AttributeError):
                pass
        else:
            produit_ids = request.POST.getlist("produit_id[]")
            quantites   = request.POST.getlist("quantite[]")
            prix_list   = request.POST.getlist("prix_unitaire[]")

        if not produit_ids:
            msg = "Ajoutez au moins un article."
            if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("ajax") == "1":
                return JsonResponse({"success": False, "error": msg}, status=400)
            messages.error(request, msg)
            return redirect("nouvelle_vente")

        vente = None
        if brouillon_id:
            try:
                vente = Vente.objects.get(pk=brouillon_id, vendeur=request.user, statut="brouillon")
                vente.lignes.all().delete()
            except Vente.DoesNotExist:
                vente = None

        if not vente:
            vente = Vente(client=client, vendeur=request.user, profil_tarifaire=profil, note=note)
        else:
            vente.client = client
            vente.profil_tarifaire = profil
            vente.note = note

        if not is_brouillon:
            vente.statut = Vente.Statut.VALIDEE
            vente.validee_at = timezone.now()
        vente.save()

        for pid, qty, prix in zip(produit_ids, quantites, prix_list):
            try:
                prod = Produit.objects.get(pk=int(pid))
                # Récupérer les champs optionnels depuis le panier JSON
                ligne_data = {}
                if panier_json:
                    try:
                        lignes_panier = json.loads(panier_json)
                        idx_ligne = list(produit_ids).index(str(pid))
                        if idx_ligne < len(lignes_panier):
                            l = lignes_panier[idx_ligne]
                            ligne_data['dimensions_speciales'] = l.get('dimensions', '')
                            ligne_data['qualite'] = l.get('qualite', '')
                    except (ValueError, IndexError, AttributeError):
                        pass
                from decimal import Decimal
                try:
                    qte_val = Decimal(str(qty).replace(",", "."))
                    prix_val = Decimal(str(prix).replace(",", "."))
                except Exception:
                    qte_val = Decimal("1")
                    prix_val = Decimal("0")

                # Vérifier le stock si non-brouillon
                if not is_brouillon:
                    try:
                        from stock.models import StockProduit
                        stock_obj, _ = StockProduit.objects.get_or_create(produit=prod)
                        if stock_obj.quantite < qte_val:
                            msg = (
                                f"Stock insuffisant pour '{prod.nom}' : "
                                f"{stock_obj.quantite} disponible(s), {qte_val} demandé(s)."
                            )
                            vente.delete()
                            if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("ajax") == "1":
                                return JsonResponse({"success": False, "error": msg}, status=400)
                            messages.error(request, msg)
                            return redirect("nouvelle_vente")
                    except Exception:
                        pass

                LigneVente.objects.create(
                    vente=vente,
                    produit=prod,
                    quantite=qte_val,
                    prix_unitaire=prix_val,
                    dimensions_speciales=ligne_data.get('dimensions_speciales', ''),
                    qualite=ligne_data.get('qualite', ''),
                )

                # Déduire du stock si vente validée (sortie automatique)
                if not is_brouillon:
                    from stock.models import MouvementStock
                    MouvementStock.objects.create(
                        produit=prod,
                        type_mouvement=MouvementStock.Type.SORTIE,
                        quantite=qte_val,
                        note=f"Vente {vente.reference}",
                        auteur=request.user,
                    )


            except (Produit.DoesNotExist, ValueError, TypeError):
                pass

        vente.recalculer_total()

        # Réponse AJAX / fetch directe (impression en arrière-plan sans quitter la page)
        if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("ajax") == "1":
            if is_brouillon:
                return JsonResponse({
                    "success": True,
                    "statut": "brouillon",
                    "reference": vente.reference,
                    "message": f"Brouillon {vente.reference} sauvegardé.",
                })
            # Config entreprise pour l'en-tête du ticket
            config = None
            try:
                from accounts.models import ConfigurationEntreprise
                config = ConfigurationEntreprise.objects.first()
            except Exception:
                pass

            ticket_html = render_to_string("ventes/ticket.html", {
                "vente": vente,
                "config": config,
                "is_direct_print": True,
            }, request=request)


            return JsonResponse({
                "success": True,
                "statut": "validee",
                "reference": vente.reference,
                "vente_id": vente.pk,
                "montant_total": float(vente.montant_total),
                "ticket_url": reverse("ticket_vente", kwargs={"pk": vente.pk}),
                "ticket_html": ticket_html,
                "message": f"Vente {vente.reference} validée.",
            })


        if is_brouillon:
            messages.success(request, f"Brouillon {vente.reference} sauvegarde.")
            return redirect("historique_ventes")
        else:
            messages.success(request, f"Vente {vente.reference} validée et ticket imprimé.")
            return redirect(f"/ventes/nouvelle/?print_ticket={vente.pk}")
    return redirect("nouvelle_vente")



@login_required
def tableau_de_bord_ventes(request):
    vendeur_id = request.GET.get("vendeur", "")
    qs = Vente.objects.select_related("client", "vendeur").all()
    if request.user.est_vendeur:
        qs = qs.filter(vendeur=request.user)
    elif vendeur_id:
        qs = qs.filter(vendeur_id=vendeur_id)

    validees = qs.filter(statut="validee")
    ca_total = validees.aggregate(t=Sum("montant_total"))["t"] or 0
    nb_validees = validees.count()
    montant_moyen = (ca_total / nb_validees) if nb_validees > 0 else 0
    nb_clients = validees.values("client").distinct().count()

    brouillons = qs.filter(statut="brouillon").order_by("-created_at")
    dernier_brouillon = brouillons.first()

    recentes = qs.order_by("-created_at")[:10]

    repartition_clients = (
        validees.values("client__nom", "profil_tarifaire")
        .annotate(total=Sum("montant_total"), nb=Count("id"))
        .order_by("-total")[:4]
    )

    from accounts.models import User
    vendeurs = User.objects.filter(role="vendeur") if request.user.est_admin else []
    target_vendeur = (
        User.objects.filter(pk=vendeur_id).first() if vendeur_id
        else (request.user if request.user.est_vendeur else (User.objects.filter(role="vendeur").first() or request.user))
    )

    ctx = {
        "ca_total": ca_total,
        "nb_validees": nb_validees,
        "montant_moyen": montant_moyen,
        "nb_clients": nb_clients,
        "nb_brouillons": brouillons.count(),
        "dernier_brouillon": dernier_brouillon,
        "ventes_recentes": recentes,
        "repartition_clients": repartition_clients,
        "target_vendeur": target_vendeur,
        "vendeurs": vendeurs,
    }
    return render(request, "ventes/tableau_de_bord.html", ctx)


@login_required
def historique_ventes(request):
    qs_base = Vente.objects.select_related("client", "vendeur").all()
    if request.user.est_vendeur:
        qs_base = qs_base.filter(vendeur=request.user)

    nb_total = qs_base.count()
    nb_validees = qs_base.filter(statut="validee").count()
    nb_brouillons = qs_base.filter(statut="brouillon").count()
    nb_annulees = qs_base.filter(statut="annulee").count()

    qs = qs_base
    q = request.GET.get("q", "")
    statut = request.GET.get("statut", "")
    categorie = request.GET.get("categorie", "")
    client_id = request.GET.get("client", "")
    vendeur_id = request.GET.get("vendeur", "")
    date_str = request.GET.get("date", "")

    if q:
        qs = qs.filter(Q(reference__icontains=q) | Q(client__nom__icontains=q) | Q(note__icontains=q))
    if statut:
        qs = qs.filter(statut=statut)
    if categorie:
        qs = qs.filter(lignes__produit__categorie=categorie).distinct()
    if client_id:
        qs = qs.filter(client_id=client_id)
    if vendeur_id and request.user.est_admin:
        qs = qs.filter(vendeur_id=vendeur_id)
    if date_str:
        try:
            qs = qs.filter(created_at__date=datetime.date.fromisoformat(date_str))
        except ValueError:
            pass

    from accounts.models import User
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

    # Totaux calculés sur l'ensemble des résultats filtrés
    validees_qs = qs.filter(statut="validee")
    total_valide = sum(float(v.montant_total) for v in validees_qs)
    nb_validees_filtrees = validees_qs.count()
    nb_resultats_filtres = qs.count()

    # Pagination : 15 ventes par page ordonnées par date décroissante
    paginator = Paginator(qs.order_by("-created_at"), 15)
    page_number = request.GET.get("page", 1)
    try:
        page_obj = paginator.page(page_number)
    except (EmptyPage, PageNotAnInteger):
        page_obj = paginator.page(1)

    target_vendeur = (
        User.objects.filter(pk=vendeur_id).first() if vendeur_id
        else (request.user if request.user.est_vendeur else (User.objects.filter(role="vendeur").first() or request.user))
    )

    ctx = {
        "page_obj": page_obj,
        "ventes": page_obj.object_list,
        "paginator": paginator,
        "clients": Client.objects.filter(actif=True),
        "vendeurs": User.objects.filter(role="vendeur") if request.user.est_admin else [],
        "target_vendeur": target_vendeur,
        "statut_filtre": statut,
        "date_filtre": date_str,
        "q_filtre": q,
        "categorie_filtre": categorie,
        "client_filtre": client_id,
        "vendeur_filtre": vendeur_id,
        "total_valide": total_valide,
        "nb_validees_filtrees": nb_validees_filtrees,
        "nb_resultats_filtres": nb_resultats_filtres,
        "nb_total": nb_total,
        "nb_validees": nb_validees,
        "nb_brouillons": nb_brouillons,
        "nb_annulees": nb_annulees,
    }

    if getattr(request, "htmx", False):
        return render(request, "ventes/partials/historique_table.html", ctx)
    return render(request, "ventes/historique_ventes.html", ctx)



@login_required
def detail_vente(request, pk):
    vente = get_object_or_404(Vente, pk=pk)
    if request.user.est_vendeur and vente.vendeur != request.user:
        messages.error(request, "Acces non autorise.")
        return redirect("nouvelle_vente")
    return render(request, "ventes/detail.html", {"vente": vente})


@login_required
def ticket_vente(request, pk):
    vente = get_object_or_404(Vente, pk=pk)
    if request.user.est_vendeur and vente.vendeur != request.user:
        messages.error(request, "Acces non autorise.")
        return redirect("nouvelle_vente")
    # Config entreprise pour l'en-tête du ticket
    try:
        from accounts.models import ConfigurationEntreprise
        config = ConfigurationEntreprise.objects.first()
    except Exception:
        config = None
    return render(request, "ventes/ticket.html", {"vente": vente, "config": config})



@admin_required
def vente_supprimer(request, pk):
    vente = get_object_or_404(Vente, pk=pk)
    if request.method != "POST":
        messages.error(request, "M\u00e9thode non autoris\u00e9e.")
        return redirect("detail_vente", pk=pk)

    password = request.POST.get("password", "").strip()
    if not password:
        messages.error(request, "Veuillez saisir votre mot de passe administrateur pour confirmer la suppression.")
        return redirect(request.META.get("HTTP_REFERER") or "historique_ventes")

    if not request.user.check_password(password):
        messages.error(request, "Mot de passe administrateur incorrect. Suppression annul\u00e9e par s\u00e9curit\u00e9.")
        return redirect(request.META.get("HTTP_REFERER") or "historique_ventes")

    ref = vente.reference
    is_validee = vente.statut == "validee"

    # Restitution automatique des stocks si la vente était validée
    if is_validee:
        from stock.models import MouvementStock
        from decimal import Decimal
        for ligne in vente.lignes.select_related("produit").all():
            try:
                MouvementStock.objects.create(
                    produit=ligne.produit,
                    type_mouvement=MouvementStock.Type.ENTREE,
                    quantite=Decimal(str(ligne.quantite)),
                    note=f"Restitution - suppression facture {ref}",
                    auteur=request.user,
                )
            except Exception:
                pass


    vente.delete()
    msg = f"La facture {ref} a \u00e9t\u00e9 d\u00e9finitivement supprim\u00e9e"
    if is_validee:
        msg += " et les quantit\u00e9s ont \u00e9t\u00e9 r\u00e9int\u00e9gr\u00e9es au stock."
    else:
        msg += "."
    messages.success(request, msg)
    return redirect("historique_ventes")


def _get_taux_change():
    from decimal import Decimal
    from accounts.models import ConfigurationEntreprise
    try:
        cfg = ConfigurationEntreprise.get()
        rate = Decimal(cfg.taux_change or 0)
        return rate if rate > 0 else Decimal("2850")
    except Exception:
        return Decimal("2850")


def _to_usd(amount, rate):
    from decimal import Decimal, ROUND_HALF_UP
    r = Decimal(rate or 0)
    if r <= 0:
        r = Decimal("2850")
    return (Decimal(amount or 0) / r).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _resume_jour_vendeur(user, date_cible, taux=None):
    """Calcule le résumé complet de caisse d'un vendeur pour une date donnée (CDF et USD)."""
    from finances.models import EntreeCaisse, Depense
    from decimal import Decimal

    rate = Decimal(taux) if taux and Decimal(taux) > 0 else _get_taux_change()

    ventes_validees = list(
        Vente.objects.filter(vendeur=user, statut="validee", validee_at__date=date_cible)
        .select_related("client")
        .order_by("validee_at")
    )
    for v in ventes_validees:
        v.montant_usd = _to_usd(v.montant_total, rate)

    entrees_validees = list(
        EntreeCaisse.objects.filter(auteur=user, statut="validee", date__date=date_cible)
        .order_by("date")
    )
    for e in entrees_validees:
        e.montant_usd = _to_usd(e.montant, rate)

    depenses_approuvees = list(
        Depense.objects.filter(auteur=user, statut="approuvee", approuvee_at__date=date_cible)
        .order_by("approuvee_at")
    )
    for d in depenses_approuvees:
        d.montant_usd = _to_usd(d.montant_total, rate)

    depenses_attente = list(
        Depense.objects.filter(auteur=user, statut="en_attente", date__date=date_cible)
        .order_by("date")
    )
    for d in depenses_attente:
        d.montant_usd = _to_usd(d.montant_total, rate)

    total_ventes = sum((Decimal(v.montant_total or 0) for v in ventes_validees), Decimal("0"))
    nb_ventes = len(ventes_validees)
    total_entrees = sum((Decimal(e.montant or 0) for e in entrees_validees), Decimal("0"))
    total_depenses = sum((Decimal(d.montant_total or 0) for d in depenses_approuvees), Decimal("0"))
    nb_depenses_attente = len(depenses_attente)
    nb_brouillons = Vente.objects.filter(
        vendeur=user, statut="brouillon", updated_at__date=date_cible
    ).count()

    solde_theorique = total_ventes + total_entrees - total_depenses
    return {
        "ventes_validees": ventes_validees,
        "entrees_validees": entrees_validees,
        "depenses_approuvees": depenses_approuvees,
        "depenses_attente": depenses_attente,
        "nb_ventes": nb_ventes,
        "total_ventes": total_ventes,
        "total_ventes_usd": _to_usd(total_ventes, rate),
        "total_entrees": total_entrees,
        "total_entrees_usd": _to_usd(total_entrees, rate),
        "total_depenses": total_depenses,
        "total_depenses_usd": _to_usd(total_depenses, rate),
        "nb_depenses_attente": nb_depenses_attente,
        "nb_brouillons": nb_brouillons,
        "solde_theorique": solde_theorique,
        "solde_theorique_usd": _to_usd(solde_theorique, rate),
        "taux_change": rate,
    }


@vendeur_required
def cloture_journaliere(request):
    from decimal import Decimal, InvalidOperation
    today = timezone.now().date()
    user = request.user
    taux = _get_taux_change()
    cloture = ClotureJournaliere.objects.filter(vendeur=user, date=today).first()
    resume = _resume_jour_vendeur(user, today, taux=(cloture.taux_change if cloture else taux))

    if request.method == "POST":
        if cloture:
            messages.info(request, "Votre journée est déjà clôturée.")
            return redirect("cloture_rapport", pk=cloture.pk)

        raw_montant = (request.POST.get("montant_compte") or "").replace(" ", "").replace(",", ".").strip()
        try:
            montant_compte = Decimal(raw_montant) if raw_montant else resume["solde_theorique"]
            if montant_compte < 0:
                raise InvalidOperation()
        except (InvalidOperation, ValueError):
            messages.error(request, "Veuillez saisir un montant valide (chiffre positif ou zéro).")
            return redirect("cloture_journaliere")

        note = (request.POST.get("note") or "").strip()
        ecart = montant_compte - resume["solde_theorique"]

        new_cloture = ClotureJournaliere.objects.create(
            date=today,
            vendeur=user,
            nb_ventes=resume["nb_ventes"],
            total_ventes=resume["total_ventes"],
            total_entrees=resume["total_entrees"],
            total_depenses=resume["total_depenses"],
            solde_theorique=resume["solde_theorique"],
            montant_compte=montant_compte,
            ecart=ecart,
            taux_change=taux,
            note=note,
        )
        messages.success(request, "Votre caisse du jour a bien été clôturée. Voici votre rapport prêt à imprimer.")
        return redirect(f"{reverse('cloture_rapport', kwargs={'pk': new_cloture.pk})}?nouveau=1")

    historique_clotures = ClotureJournaliere.objects.filter(vendeur=user).order_by("-date")[:10]
    return render(request, "ventes/cloture_journaliere.html", {
        "today": today,
        "cloture": cloture,
        "resume": resume,
        "taux_change": cloture.taux_change if cloture else taux,
        "taux_change_js": f"{(cloture.taux_change if cloture else taux):.2f}",
        "historique_clotures": historique_clotures,
    })


@login_required
def cloture_rapport(request, pk):
    from accounts.models import ConfigurationEntreprise
    cloture = get_object_or_404(ClotureJournaliere.objects.select_related("vendeur", "validee_par"), pk=pk)
    if not (request.user.est_admin or cloture.vendeur_id == request.user.pk):
        messages.error(request, "Vous n'avez pas accès à ce rapport.")
        return redirect("nouvelle_vente")

    taux = cloture.taux_change if cloture.taux_change and cloture.taux_change > 0 else _get_taux_change()
    resume = _resume_jour_vendeur(cloture.vendeur, cloture.date, taux=taux)
    try:
        config = ConfigurationEntreprise.get()
    except Exception:
        config = None

    back_url = reverse("clotures_liste") if request.user.est_admin else reverse("cloture_journaliere")
    return render(request, "ventes/rapport_cloture.html", {
        "cloture": cloture,
        "resume": resume,
        "taux": taux,
        "config": config,
        "nouveau": request.GET.get("nouveau") == "1",
        "auto_print": request.GET.get("auto_print") == "1",
        "back_url": back_url,
    })


@admin_required
def clotures_liste(request):
    from accounts.models import User
    today = timezone.now().date()
    taux = _get_taux_change()
    date_filtre = request.GET.get("date", "")
    vendeur_filtre = request.GET.get("vendeur", "")

    clotures = ClotureJournaliere.objects.select_related("vendeur", "validee_par").all()
    if date_filtre:
        clotures = clotures.filter(date=date_filtre)
    if vendeur_filtre:
        clotures = clotures.filter(vendeur_id=vendeur_filtre)

    clotures_jour = ClotureJournaliere.objects.filter(date=date_filtre or today)
    nb_clotures_jour = clotures_jour.count()
    total_declare_jour = clotures_jour.aggregate(t=Sum("montant_compte"))["t"] or 0
    ecart_total_jour = clotures_jour.aggregate(t=Sum("ecart"))["t"] or 0
    nb_a_verifier = ClotureJournaliere.objects.filter(validee_par_admin=False).count()

    vendeurs = User.objects.filter(role="vendeur").order_by("first_name", "username")
    return render(request, "ventes/clotures_liste.html", {
        "clotures": clotures[:100],
        "vendeurs": vendeurs,
        "date_filtre": date_filtre,
        "vendeur_filtre": vendeur_filtre,
        "today": today,
        "taux_change": taux,
        "nb_clotures_jour": nb_clotures_jour,
        "total_declare_jour": total_declare_jour,
        "total_declare_jour_usd": _to_usd(total_declare_jour, taux),
        "ecart_total_jour": ecart_total_jour,
        "ecart_total_jour_usd": _to_usd(ecart_total_jour, taux),
        "nb_a_verifier": nb_a_verifier,
    })


@admin_required
def cloture_valider_admin(request, pk):
    if request.method == "POST":
        cloture = get_object_or_404(ClotureJournaliere, pk=pk)
        cloture.validee_par_admin = True
        cloture.validee_at = timezone.now()
        cloture.validee_par = request.user
        cloture.save(update_fields=["validee_par_admin", "validee_at", "validee_par"])
        messages.success(request, f"Clôture de {cloture.vendeur} ({cloture.date}) confirmée.")
    return redirect("clotures_liste")


@admin_required
def cloture_rouvrir(request, pk):
    if request.method == "POST":
        cloture = get_object_or_404(ClotureJournaliere, pk=pk)
        vendeur_nom = str(cloture.vendeur)
        date_str = cloture.date.strftime("%d/%m/%Y")
        cloture.delete()
        messages.success(request, f"La caisse de {vendeur_nom} du {date_str} a été rouverte.")
    return redirect("clotures_liste")


def offline(request):
    return render(request, "offline.html")
