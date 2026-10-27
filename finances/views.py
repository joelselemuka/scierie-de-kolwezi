from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum, Q
import datetime

from .models import Depense, LigneDepense, EntreeCaisse, EcheanceRecurrente, PaiementEcheance
from accounts.decorators import admin_required, vendeur_required
from ventes.models import Vente


# ──── DEPENSES ─────────────────────────────────────────────────────────────────

@login_required
def depenses_liste(request):
    if request.user.est_admin:
        qs = Depense.objects.select_related("auteur", "approuvee_par").prefetch_related("lignes")
    else:
        qs = Depense.objects.filter(auteur=request.user).select_related("auteur").prefetch_related("lignes")

    date_str = request.GET.get("date", "")
    vendeur_id = request.GET.get("vendeur", "")
    statut = request.GET.get("statut", "")

    if date_str:
        try:
            qs = qs.filter(date__date=datetime.date.fromisoformat(date_str))
        except ValueError:
            pass
    if vendeur_id and request.user.est_admin:
        qs = qs.filter(auteur_id=vendeur_id)
    if statut:
        qs = qs.filter(statut=statut)

    today = timezone.now().date()
    en_attente_qs = Depense.objects.filter(statut="en_attente")
    from accounts.models import User
    vendeurs = User.objects.filter(role="vendeur")

    selected_depense = None
    sel_id = request.GET.get("sel")
    if sel_id:
        try:
            selected_depense = Depense.objects.prefetch_related("lignes").get(pk=sel_id)
        except Depense.DoesNotExist:
            pass
    if not selected_depense:
        selected_depense = en_attente_qs.first() or qs.first()

    historique_decisions = Depense.objects.filter(
        statut__in=["approuvee", "refusee"]
    ).select_related("auteur", "approuvee_par").order_by("-date")[:5]

    ctx = {
        "depenses": qs,
        "vendeurs": vendeurs,
        "filtre_date": date_str,
        "filtre_vendeur": vendeur_id,
        "filtre_statut": statut,
        "kpi_en_attente": en_attente_qs.count(),
        "kpi_montant_attente": en_attente_qs.aggregate(t=Sum("montant_total"))["t"] or 0,
        "kpi_approuvees_jour": Depense.objects.filter(
            statut="approuvee", approuvee_at__date=today
        ).aggregate(t=Sum("montant_total"))["t"] or 0,
        "kpi_solde_jour": (
            (Vente.objects.filter(statut="validee", created_at__date=today).aggregate(t=Sum("montant_total"))["t"] or 0)
            + (EntreeCaisse.objects.filter(validee=True, date__date=today).aggregate(t=Sum("montant"))["t"] or 0)
            - (Depense.objects.filter(statut="approuvee", approuvee_at__date=today).aggregate(t=Sum("montant_total"))["t"] or 0)
        ),
        "selected_depense": selected_depense,
        "historique_decisions": historique_decisions,
    }

    if getattr(request, "htmx", False):
        return render(request, "finances/partials/depenses_table.html", ctx)
    return render(request, "finances/depenses_liste.html", ctx)


@login_required
def depense_detail(request, pk):
    depense = get_object_or_404(
        Depense.objects.select_related("auteur", "approuvee_par").prefetch_related("lignes"),
        pk=pk
    )
    if not request.user.est_admin and depense.auteur != request.user:
        messages.error(request, "Accès non autorisé.")
        return redirect("depenses_liste")
    return render(request, "finances/partials/depense_detail.html", {
        "selected_depense": depense,
        "request": request,
    })


@login_required
def depense_modifier(request, pk):
    depense = get_object_or_404(
        Depense.objects.select_related("auteur").prefetch_related("lignes"),
        pk=pk
    )
    # Seul le vendeur ayant soumis cette demande de dépense peut la modifier (l'admin ne le peut pas)
    if depense.auteur != request.user:
        messages.error(request, "Seul le vendeur ayant soumis cette demande de dépense peut la modifier.")
        return redirect("depenses_liste")
    if depense.statut != Depense.Statut.EN_ATTENTE:
        messages.error(request, "Seules les dépenses encore en attente peuvent être modifiées.")
        return redirect(f"/finances/depenses/?sel={depense.pk}")

    if request.method == "POST":
        motifs = request.POST.getlist("motif[]")
        montants = request.POST.getlist("montant[]")
        lignes_valides = []
        for m, mo in zip(motifs, montants):
            if m.strip() and mo.strip():
                try:
                    lignes_valides.append((m.strip(), float(mo.replace(",", "."))))
                except ValueError:
                    pass

        if not lignes_valides:
            messages.error(request, "Veuillez renseigner au moins une ligne valide.")
            return redirect(f"/finances/depenses/?sel={depense.pk}")

        # Remplacement des lignes et recalcul du total
        depense.lignes.all().delete()
        for m, mo in lignes_valides:
            LigneDepense.objects.create(depense=depense, motif=m, montant=mo)
        depense.recalculer_total()
        messages.success(request, f"Dépense {depense.reference} modifiée avec succès.")
        return redirect(f"/finances/depenses/?sel={depense.pk}")

    return render(request, "finances/partials/depense_modifier_modal.html", {
        "depense": depense,
    })


@admin_required
def depense_approuver(request, pk):
    if request.method == "POST":
        d = get_object_or_404(Depense, pk=pk)
        d.statut = Depense.Statut.APPROUVEE
        d.approuvee_par = request.user
        d.approuvee_at = timezone.now()
        d.save()
        messages.success(request, f"Depense {d.reference} approuvee.")
    return redirect(request.META.get("HTTP_REFERER", "depenses_liste"))


@admin_required
def depense_refuser(request, pk):
    if request.method == "POST":
        d = get_object_or_404(Depense, pk=pk)
        d.statut = Depense.Statut.REFUSEE
        d.motif_refus = request.POST.get("motif_refus", "")
        d.approuvee_par = request.user
        d.approuvee_at = timezone.now()
        d.save()
        messages.success(request, f"Depense {d.reference} refusee.")
    return redirect(request.META.get("HTTP_REFERER", "depenses_liste"))


@vendeur_required
def depense_creer(request):
    if request.method == "POST":
        motifs = request.POST.getlist("motif[]")
        montants = request.POST.getlist("montant[]")

        lignes_valides = []
        for m, mo in zip(motifs, montants):
            if m.strip() and mo.strip():
                try:
                    lignes_valides.append((m.strip(), float(mo.replace(",", "."))))
                except ValueError:
                    pass

        if not lignes_valides:
            messages.error(request, "Ajoutez au moins une ligne.")
            return redirect(request.META.get("HTTP_REFERER", "nouvelle_vente"))

        montant_demande = sum(mo for _, mo in lignes_valides)

        # ── Vérification caisse disponible ──────────────────────────────────
        from django.utils.timezone import localtime
        from django.db.models import Sum as DSum
        from ventes.models import Vente as VenteModel
        today_local = localtime(timezone.now()).date()

        ca_jour = VenteModel.objects.filter(
            statut="validee", created_at__date=today_local
        ).aggregate(t=DSum("montant_total"))["t"] or 0

        entrees_jour = EntreeCaisse.objects.filter(
            statut="validee", date__date=today_local
        ).aggregate(t=DSum("montant"))["t"] or 0

        depenses_engagees = Depense.objects.filter(
            statut__in=["en_attente", "approuvee"],
            date__date=today_local,
        ).aggregate(t=DSum("montant_total"))["t"] or 0

        caisse_dispo = float(ca_jour) + float(entrees_jour) - float(depenses_engagees)

        if montant_demande > caisse_dispo and caisse_dispo >= 0:
            messages.error(
                request,
                f"Montant demandé ({montant_demande:,.0f} FC) supérieur à la caisse disponible ({caisse_dispo:,.0f} FC). Demande refusée."
            )
            return redirect(request.META.get("HTTP_REFERER", "nouvelle_vente"))
        # ────────────────────────────────────────────────────────────────────

        d = Depense.objects.create(auteur=request.user)
        for m, mo in lignes_valides:
            LigneDepense.objects.create(depense=d, motif=m, montant=mo)
        d.recalculer_total()
        request.session.pop("depense_brouillon", None)
        messages.success(request, f"Demande {d.reference} soumise a validation.")
    return redirect(request.META.get("HTTP_REFERER", "nouvelle_vente"))


@login_required
def depense_supprimer(request, pk):
    if request.method == "POST":
        d = get_object_or_404(Depense, pk=pk)
        # Seul le vendeur ayant soumis cette demande de dépense peut la supprimer (l'admin ne le peut pas)
        if d.auteur != request.user:
            messages.error(request, "Seul le vendeur ayant soumis cette demande de dépense peut la supprimer.")
            return redirect("depenses_liste")
        if d.statut != Depense.Statut.EN_ATTENTE:
            messages.error(request, "Seules les dépenses encore en attente peuvent être supprimées.")
            return redirect("depenses_liste")
        ref = d.reference
        d.delete()
        messages.success(request, f"Dépense {ref} supprimée avec succès.")
    return redirect("depenses_liste")


# ──── ENTREES ──────────────────────────────────────────────────────────────────

@login_required
def entrees_liste(request):
    if request.user.est_admin:
        qs = EntreeCaisse.objects.select_related("auteur")
    else:
        qs = EntreeCaisse.objects.filter(auteur=request.user).select_related("auteur")

    date_str = request.GET.get("date", "")
    auteur_id = request.GET.get("auteur", "")
    motif_f = request.GET.get("motif", "")

    if date_str:
        try:
            qs = qs.filter(date__date=datetime.date.fromisoformat(date_str))
        except ValueError:
            pass
    if auteur_id and request.user.est_admin:
        qs = qs.filter(auteur_id=auteur_id)
    if motif_f:
        qs = qs.filter(motif=motif_f)

    # Calcul dynamique des KPIs selon le filtre actif
    kpi_total_entrees = qs.aggregate(t=Sum("montant"))["t"] or 0
    kpis_motifs = {
        "sciage": qs.filter(motif="sciage").aggregate(t=Sum("montant"))["t"] or 0,
        "vente_charges": qs.filter(motif="vente_charges").aggregate(t=Sum("montant"))["t"] or 0,
        "locations": qs.filter(motif="locations").aggregate(t=Sum("montant"))["t"] or 0,
        "autres": qs.filter(motif="autres").aggregate(t=Sum("montant"))["t"] or 0,
    }

    today = timezone.now().date()
    from ventes.models import Vente
    total_ventes = Vente.objects.filter(statut="validee").aggregate(t=Sum("montant_total"))["t"] or 0
    total_entrees_all = EntreeCaisse.objects.filter(statut="validee").aggregate(t=Sum("montant"))["t"] or 0
    total_depenses_all = Depense.objects.filter(statut="approuvee").aggregate(t=Sum("montant_total"))["t"] or 0
    solde_comptabilise = total_ventes + total_entrees_all - total_depenses_all

    from accounts.models import User
    vendeurs = User.objects.filter(role="vendeur")

    selected_entree = None
    sel_id = request.GET.get("sel")
    if sel_id:
        try:
            selected_entree = EntreeCaisse.objects.get(pk=sel_id)
        except EntreeCaisse.DoesNotExist:
            pass

    if not selected_entree:
        selected_entree = qs.first()

    ctx = {
        "entrees": qs,
        "vendeurs": vendeurs,
        "filtre_date": date_str,
        "filtre_auteur": auteur_id,
        "filtre_motif": motif_f,
        "kpi_total_entrees": kpi_total_entrees,
        "kpis_motifs": kpis_motifs,
        "solde_comptabilise": solde_comptabilise,
        "selected_entree": selected_entree,
    }

    if getattr(request, "htmx", False):
        if request.headers.get("HX-Target") == "entrees-table-container":
            return render(request, "finances/partials/entrees_table.html", ctx)
        return render(request, "finances/partials/entrees_content.html", ctx)
    return render(request, "finances/entrees_liste.html", ctx)


@login_required
def entree_creer(request):
    if request.method == "POST":
        motifs = request.POST.getlist("motif[]")
        montants = request.POST.getlist("montant[]")
        details = request.POST.getlist("motif_detail[]")

        if not motifs:
            m = request.POST.get("motif", "autres")
            mo = request.POST.get("montant", "0")
            md = request.POST.get("motif_detail", "")
            if m and mo:
                motifs = [m]
                montants = [mo]
                details = [md]

        creees = []
        for i, (m, mo) in enumerate(zip(motifs, montants)):
            if not m or not str(mo).strip():
                continue
            try:
                mo_val = float(str(mo).replace(",", "."))
            except ValueError:
                continue
            if mo_val <= 0:
                continue

            md = details[i] if i < len(details) else ""
            e = EntreeCaisse.objects.create(
                auteur=request.user,
                motif=m,
                motif_detail=md,
                montant=mo_val,
                note="",
                statut=EntreeCaisse.Statut.VALIDEE,
                validee=True,
                validee_par=request.user,
            )
            creees.append(e)

        is_ajax = (
            request.headers.get("x-requested-with") == "XMLHttpRequest"
            or request.META.get("HTTP_X_REQUESTED_WITH") == "XMLHttpRequest"
        )

        if not creees:
            msg = "Veuillez renseigner au moins une entrée valide."
            if is_ajax:
                return JsonResponse({"success": False, "error": msg}, status=400)
            messages.error(request, msg)
            return redirect(request.META.get("HTTP_REFERER", "nouvelle_vente"))

        total_ajoute = sum(float(e.montant) for e in creees)
        today = timezone.now().date()
        from ventes.models import Vente
        ventes_today_amount = (
            Vente.objects.filter(vendeur=request.user, statut="validee", validee_at__date=today)
            .aggregate(t=Sum("montant_total"))["t"] or 0
        )
        entrees_today_amount = (
            EntreeCaisse.objects.filter(auteur=request.user, statut="validee", date__date=today)
            .aggregate(t=Sum("montant"))["t"] or 0
        )
        depenses_today_amount = (
            Depense.objects.filter(auteur=request.user, statut="approuvee", approuvee_at__date=today)
            .aggregate(t=Sum("montant_total"))["t"] or 0
        )
        solde_today = float(ventes_today_amount) + float(entrees_today_amount) - float(depenses_today_amount)

        if is_ajax:
            return JsonResponse({
                "success": True,
                "total_ajoute": total_ajoute,
                "entrees_today_amount": float(entrees_today_amount),
                "solde_today": solde_today,
                "message": f"Entrée de {total_ajoute:,.0f} FC enregistrée avec succès. Solde mis à jour."
            })

        messages.success(request, f"Entrée de {total_ajoute:,.0f} FC enregistrée et validée. Solde mis à jour.")
        return redirect(request.META.get("HTTP_REFERER", "nouvelle_vente"))
    return redirect("nouvelle_vente")


@login_required
def entree_detail(request, pk):
    entree = get_object_or_404(EntreeCaisse.objects.select_related("auteur"), pk=pk)
    if not request.user.est_admin and entree.auteur != request.user:
        messages.error(request, "Accès non autorisé.")
        return redirect("entrees_liste")
    return render(request, "finances/partials/entree_detail.html", {
        "selected_entree": entree,
        "request": request,
    })


@login_required
def entree_modifier(request, pk):
    entree = get_object_or_404(EntreeCaisse, pk=pk)
    if not request.user.est_admin and entree.auteur != request.user:
        messages.error(request, "Vous n'avez pas les droits pour modifier cette entrée.")
        return redirect("entrees_liste")

    if request.method == "POST":
        motif = request.POST.get("motif", entree.motif)
        motif_detail = request.POST.get("motif_detail", "")
        note = request.POST.get("note", "")
        try:
            montant = float(request.POST.get("montant", "0").replace(",", "."))
        except ValueError:
            montant = 0

        if montant <= 0:
            messages.error(request, "Veuillez spécifier un montant supérieur à 0.")
            return redirect(f"/finances/entrees/?sel={entree.pk}")

        entree.motif = motif
        entree.motif_detail = motif_detail
        entree.note = note
        entree.montant = montant
        entree.save()

        messages.success(request, f"Entrée {entree.reference} modifiée avec succès.")
        return redirect(f"/finances/entrees/?sel={entree.pk}")

    return render(request, "finances/partials/entree_modifier_modal.html", {
        "entree": entree,
    })


@login_required
def entree_supprimer(request, pk):
    if request.method == "POST":
        if not request.user.est_admin:
            messages.error(request, "Seul l'administrateur est autorisé à supprimer une entrée de caisse.")
            return redirect("entrees_liste")
        e = get_object_or_404(EntreeCaisse, pk=pk)
        ref = e.reference
        montant = float(e.montant)
        e.delete()
        messages.success(request, f"Entrée {ref} ({montant:,.0f} FC) supprimée avec succès. Le solde de caisse a été actualisé.")
    referer = request.META.get("HTTP_REFERER")
    if referer and "entrees" in referer:
        return redirect(referer)
    return redirect("entrees_liste")


# ──── ECHEANCES ────────────────────────────────────────────────────────────────

@admin_required
def echeances_liste(request):
    qs = EcheanceRecurrente.objects.filter(actif=True).prefetch_related("paiements")

    mois = request.GET.get("mois", "")
    annee = request.GET.get("annee", "")
    statut_f = request.GET.get("statut", "")
    type_f = request.GET.get("type", "")

    if mois:
        qs = qs.filter(prochaine_echeance__month=mois)
    if annee:
        qs = qs.filter(prochaine_echeance__year=annee)
    if type_f:
        qs = qs.filter(type_echeance=type_f)

    all_ech = list(qs)
    if statut_f:
        all_ech = [e for e in all_ech if e.statut_affichage == statut_f]

    order = {"en_retard": 0, "a_regler": 1, "ok": 2, "payee": 3}
    all_ech.sort(key=lambda e: order.get(e.statut_affichage, 9))

    today = datetime.date.today()
    toutes_echeances = EcheanceRecurrente.objects.filter(actif=True).order_by("prochaine_echeance")
    echeances_en_retard = [e for e in toutes_echeances if e.statut_affichage == "en_retard"]
    echeances_urgentes = [e for e in toutes_echeances if e.statut_affichage == "a_regler"]
    echeances_a_venir = [e for e in toutes_echeances if e.statut_affichage == "ok" and e.jours_restants <= 15]

    selected_echeance = None
    sel_id = request.GET.get("sel")
    if sel_id:
        try:
            selected_echeance = EcheanceRecurrente.objects.prefetch_related(
                "paiements__enregistre_par"
            ).get(pk=sel_id)
        except EcheanceRecurrente.DoesNotExist:
            pass

    if not selected_echeance and all_ech:
        selected_echeance = all_ech[0]
    from accounts.models import User
    ctx = {
        "echeances": all_ech,
        "filtre_mois": mois,
        "filtre_annee": annee,
        "filtre_statut": statut_f,
        "filtre_type": type_f,
        "annees": list(range(2024, 2028)),
        "mois_list": [
            (1, "Janvier"), (2, "Fevrier"), (3, "Mars"), (4, "Avril"),
            (5, "Mai"), (6, "Juin"), (7, "Juillet"), (8, "Aout"),
            (9, "Septembre"), (10, "Octobre"), (11, "Novembre"), (12, "Decembre"),
        ],
        "selected_echeance": selected_echeance,
        "admins": User.objects.filter(role="admin"),
        "today": today,
        "echeances_en_retard": echeances_en_retard,
        "echeances_urgentes": echeances_urgentes,
        "echeances_a_venir": echeances_a_venir,
        "total_en_retard": sum(float(e.montant or 0) for e in echeances_en_retard),
        "total_urgent": sum(float(e.montant or 0) for e in echeances_urgentes),
    }

    if getattr(request, "htmx", False):
        return render(request, "finances/partials/echeances_table.html", ctx)
    return render(request, "finances/echeances_liste.html", ctx)


@admin_required
def echeance_creer(request):
    if request.method == "POST":
        from accounts.models import User
        libelle = request.POST.get("libelle", "")
        type_ech = request.POST.get("type_echeance", "taxes")
        cycle = request.POST.get("cycle", "mensuel")
        date_str = request.POST.get("prochaine_echeance", "")
        montant_str = request.POST.get("montant", "").replace(",", ".")
        note = request.POST.get("note", "")
        resp_id = request.POST.get("responsable", "")

        montant = float(montant_str) if montant_str else None
        try:
            prochaine = datetime.date.fromisoformat(date_str)
        except ValueError:
            messages.error(request, "Date invalide.")
            return redirect("echeances_liste")

        resp = User.objects.filter(pk=resp_id).first() if resp_id else request.user
        EcheanceRecurrente.objects.create(
            libelle=libelle, type_echeance=type_ech, cycle=cycle,
            prochaine_echeance=prochaine, montant=montant, note=note, responsable=resp
        )
        messages.success(request, f"Echeance '{libelle}' creee.")
    return redirect("echeances_liste")


@admin_required
def echeance_modifier(request, pk):
    from accounts.models import User
    e = get_object_or_404(EcheanceRecurrente, pk=pk)
    if request.method == "POST":
        e.libelle = request.POST.get("libelle", e.libelle)
        e.type_echeance = request.POST.get("type_echeance", e.type_echeance)
        e.cycle = request.POST.get("cycle", e.cycle)
        date_str = request.POST.get("prochaine_echeance", "")
        if date_str:
            try:
                e.prochaine_echeance = datetime.date.fromisoformat(date_str)
            except ValueError:
                pass
        montant_str = request.POST.get("montant", "").replace(",", ".")
        e.montant = float(montant_str) if montant_str else None
        e.note = request.POST.get("note", "")
        resp_id = request.POST.get("responsable", "")
        if resp_id:
            e.responsable = User.objects.filter(pk=resp_id).first()
        e.save()
        messages.success(request, f"Echeance '{e.libelle}' modifiee avec succes.")
        return redirect("echeances_liste")

    return render(request, "finances/partials/echeance_modifier_modal.html", {
        "echeance": e,
        "admins": User.objects.filter(role="admin"),
    })


@admin_required
def echeance_payer(request, pk):
    if request.method == "POST":
        e = get_object_or_404(EcheanceRecurrente, pk=pk)
        montant_str = request.POST.get("montant", str(e.montant or 0)).replace(",", ".")
        note = request.POST.get("note", "")
        date_str = request.POST.get("date_paiement", "")
        try:
            date_p = datetime.date.fromisoformat(date_str) if date_str else datetime.date.today()
        except ValueError:
            date_p = datetime.date.today()

        PaiementEcheance.objects.create(
            echeance=e,
            montant=float(montant_str),
            date_paiement=date_p,
            note=note,
            enregistre_par=request.user,
        )
        e.avancer_echeance()
        messages.success(request, f"Paiement enregistre pour '{e.libelle}'.")
    return redirect("echeances_liste")


@admin_required
def echeance_supprimer(request, pk):
    if request.method == "POST":
        e = get_object_or_404(EcheanceRecurrente, pk=pk)
        libelle = e.libelle
        e.delete()
        messages.success(request, f"Echeance '{libelle}' supprimee.")
    return redirect("echeances_liste")
