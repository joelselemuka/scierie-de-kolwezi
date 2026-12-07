from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum, Count, Q
from datetime import timedelta
from .models import User
from .decorators import admin_required


def accueil(request):
    """Point d'entrée racine (/) : oriente directement selon le rôle sans message d'erreur."""
    if not request.user.is_authenticated:
        return redirect("connexion")
    if request.user.est_admin:
        return redirect("dashboard_admin")
    return redirect("nouvelle_vente")


def _extract_logo_overlay_colors(cfg):
    """Extrait une couleur dominante du logo pour l'overlay de la page de connexion."""
    default_rgb = (23, 37, 84)
    default_deep = (9, 15, 31)
    if not cfg or not getattr(cfg, "logo", None):
        return f"{default_rgb[0]}, {default_rgb[1]}, {default_rgb[2]}", f"{default_deep[0]}, {default_deep[1]}, {default_deep[2]}"
    try:
        from PIL import Image
        with cfg.logo.open("rb") as f:
            img = Image.open(f)
            img.load()
            img = img.convert("RGBA")
            img.thumbnail((64, 64))
            pixels = list(img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata())
            cols = [
                (r, g, b)
                for (r, g, b, a) in pixels
                if a > 128 and (max(r, g, b) - min(r, g, b)) >= 14 and 35 < (r + g + b) < 710
            ]
            if not cols:
                cols = [(r, g, b) for (r, g, b, a) in pixels if a > 128 and (r + g + b) < 700]
            if not cols:
                return f"{default_rgb[0]}, {default_rgb[1]}, {default_rgb[2]}", f"{default_deep[0]}, {default_deep[1]}, {default_deep[2]}"
            q = Image.new("RGB", (len(cols), 1))
            q.putdata(cols)
            q2 = q.quantize(colors=6)
            counts = sorted(q2.getcolors() or [], reverse=True)
            pal = q2.getpalette() or []
            chosen = default_rgb
            for _, idx in counts:
                r, g, b = pal[idx * 3], pal[idx * 3 + 1], pal[idx * 3 + 2]
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                if lum <= 0.65:
                    chosen = (r, g, b)
                    break
            else:
                if counts:
                    idx = counts[0][1]
                    chosen = (pal[idx * 3], pal[idx * 3 + 1], pal[idx * 3 + 2])
            lum = (0.299 * chosen[0] + 0.587 * chosen[1] + 0.114 * chosen[2]) / 255.0
            if lum > 0.45:
                scale = 0.45 / lum
                chosen = tuple(max(12, int(c * scale)) for c in chosen)
            deep = tuple(max(8, int(c * 0.58)) for c in chosen)
            return f"{chosen[0]}, {chosen[1]}, {chosen[2]}", f"{deep[0]}, {deep[1]}, {deep[2]}"
    except Exception:
        return f"{default_rgb[0]}, {default_rgb[1]}, {default_rgb[2]}", f"{default_deep[0]}, {default_deep[1]}, {default_deep[2]}"


def connexion(request):
    if request.user.is_authenticated:
        if request.user.est_admin:
            return redirect("dashboard_admin")
        return redirect("nouvelle_vente")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user and user.actif:
            login(request, user)
            next_url = request.GET.get("next", "")
            admin_prefixes = ("/dashboard", "/utilisateurs", "/configuration", "/rapports", "/catalogue", "/stock")
            if not next_url or next_url == "/" or (not user.est_admin and next_url.startswith(admin_prefixes)):
                next_url = "dashboard_admin" if user.est_admin else "nouvelle_vente"
            return redirect(next_url)
        else:
            messages.error(request, "Connexion impossible. Verifiez votre identifiant et votre mot de passe, puis reessayez. Aucune session n'a ete ouverte.")

    from .models import ConfigurationEntreprise
    overlay_rgb, overlay_deep_rgb = _extract_logo_overlay_colors(ConfigurationEntreprise.get())
    return render(request, "accounts/connexion.html", {
        "login_overlay_rgb": overlay_rgb,
        "login_overlay_deep_rgb": overlay_deep_rgb,
    })


@admin_required
def dashboard_admin(request):
    from ventes.models import Vente, LigneVente
    from catalogue.models import Produit, CategorieVente
    from finances.models import Depense, EntreeCaisse

    today = timezone.now().date()
    periode_raw = request.GET.get("periode", "7")
    try:
        nb_jours = int(periode_raw)
        if nb_jours not in (7, 14, 30):
            nb_jours = 7
    except ValueError:
        nb_jours = 7

    debut = today - timedelta(days=nb_jours - 1)
    fin = today

    ventes_qs = Vente.objects.filter(
        created_at__date__gte=debut,
        created_at__date__lte=fin
    )
    ventes_validees = ventes_qs.filter(statut="validee")
    montant_total = ventes_validees.aggregate(s=Sum("montant_total"))["s"] or 0
    nb_ventes_validees = ventes_validees.count()
    nb_ventes_total = ventes_qs.count()
    nb_brouillons = ventes_qs.filter(statut="brouillon").count()
    nb_annulees = ventes_qs.filter(statut="annulee").count()
    montant_moyen = float(montant_total) / nb_ventes_validees if nb_ventes_validees else 0

    # Trésorerie complémentaire
    total_entrees = EntreeCaisse.objects.filter(
        statut="validee", date__date__gte=debut, date__date__lte=fin
    ).aggregate(s=Sum("montant"))["s"] or 0
    total_depenses = Depense.objects.filter(
        statut="approuvee", date__date__gte=debut, date__date__lte=fin
    ).aggregate(s=Sum("montant_total"))["s"] or 0
    solde_tresorerie = float(montant_total) + float(total_entrees) - float(total_depenses)

    vendeurs_actifs = User.objects.filter(role="vendeur", actif=True)
    nb_vendeurs = vendeurs_actifs.count()

    activite_raw = ventes_qs.values(
        "vendeur__first_name", "vendeur__last_name", "vendeur__username"
    ).annotate(
        validees=Count("pk", filter=Q(statut="validee")),
        brouillons=Count("pk", filter=Q(statut="brouillon")),
        annulees=Count("pk", filter=Q(statut="annulee")),
        montant=Sum("montant_total", filter=Q(statut="validee")),
    )
    activite_vendeurs = []
    for a in activite_raw:
        nom = f'{a["vendeur__first_name"]} {a["vendeur__last_name"]}'.strip()
        if not nom:
            nom = a["vendeur__username"]
        mnt = a["montant"] or 0
        pct = (float(mnt) / float(montant_total) * 100) if montant_total else 0
        activite_vendeurs.append({
            "vendeur__get_full_name": nom,
            "vendeur__username": a["vendeur__username"],
            "validees": a["validees"] or 0,
            "brouillons": a["brouillons"] or 0,
            "annulees": a["annulees"] or 0,
            "montant": mnt,
            "pct": pct,
        })
    activite_vendeurs.sort(key=lambda x: float(x["montant"]), reverse=True)

    # Stats par categorie - somme via quantite * prix_unitaire
    from django.db.models import ExpressionWrapper, DecimalField, F
    stats_categories = []
    for code, label in CategorieVente.choices:
        lignes_qs = LigneVente.objects.filter(
            produit__categorie=code,
            vente__statut="validee",
            vente__created_at__date__gte=debut,
            vente__created_at__date__lte=fin,
        )
        total_cat = lignes_qs.aggregate(
            s=Sum(ExpressionWrapper(F("quantite") * F("prix_unitaire"), output_field=DecimalField()))
        )["s"] or 0
        nb_l = lignes_qs.count()
        if total_cat > 0 or nb_l > 0:
            pct = (float(total_cat) / float(montant_total) * 100) if montant_total else 0
            stats_categories.append({
                "code": code,
                "nom": label,
                "total": total_cat,
                "nb_lignes": nb_l,
                "pct": pct
            })
    stats_categories.sort(key=lambda x: float(x["total"]), reverse=True)

    dernieres_ventes = Vente.objects.filter(statut="validee").select_related(
        "client", "vendeur"
    ).order_by("-created_at")[:8]

    # Données graphiques — évolution temporelle
    import json
    labels_jours = []
    data_ventes_chart = []
    data_ventes_count = []
    data_depenses_chart = []
    for i in range(nb_jours - 1, -1, -1):
        d = today - timedelta(days=i)
        v_day = Vente.objects.filter(statut="validee", created_at__date=d)
        montant_j = v_day.aggregate(s=Sum("montant_total"))["s"] or 0
        count_j = v_day.count()
        dep_j = Depense.objects.filter(statut="approuvee", date__date=d).aggregate(s=Sum("montant_total"))["s"] or 0
        labels_jours.append(d.strftime("%d/%m"))
        data_ventes_chart.append(float(montant_j))
        data_ventes_count.append(count_j)
        data_depenses_chart.append(float(dep_j))

    # Données graphiques — donut catégories
    labels_cat_chart = [c["nom"] for c in stats_categories]
    data_cat_chart = [float(c["total"]) for c in stats_categories]
    palette = ["#1d4ed8", "#3b82f6", "#0284c7", "#d97706", "#6366f1", "#f59e0b", "#0f172a"]
    colors_cat = palette[:len(stats_categories)]

    ctx = {
        "nb_jours": nb_jours,
        "periode_debut": debut,
        "periode_fin": fin,
        "montant_total": montant_total,
        "nb_ventes_validees": nb_ventes_validees,
        "nb_ventes_total": nb_ventes_total,
        "nb_brouillons": nb_brouillons,
        "nb_annulees": nb_annulees,
        "montant_moyen": montant_moyen,
        "total_entrees": total_entrees,
        "total_depenses": total_depenses,
        "solde_tresorerie": solde_tresorerie,
        "nb_vendeurs": nb_vendeurs,
        "vendeurs_actifs": vendeurs_actifs,
        "activite_vendeurs": activite_vendeurs,
        "stats_categories": stats_categories,
        "dernieres_ventes": dernieres_ventes,
        # Chart.js JSON series
        "labels_jours": json.dumps(labels_jours),
        "data_ventes_chart": json.dumps(data_ventes_chart),
        "data_ventes_count": json.dumps(data_ventes_count),
        "data_depenses_chart": json.dumps(data_depenses_chart),
        "labels_categories": json.dumps(labels_cat_chart),
        "data_categories": json.dumps(data_cat_chart),
        "colors_categories": json.dumps(colors_cat),
    }
    return render(request, "accounts/dashboard_admin.html", ctx)



def deconnexion(request):
    logout(request)
    return redirect("connexion")


@admin_required
def utilisateurs_liste(request):
    users = User.objects.all().order_by("role", "last_name")
    return render(request, "accounts/utilisateurs_liste.html", {"users": users})


@admin_required
def utilisateur_creer(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        prenom = request.POST.get("first_name", "").strip()
        nom = request.POST.get("last_name", "").strip()
        role = request.POST.get("role", "vendeur")
        tel = request.POST.get("telephone", "").strip()
        password = request.POST.get("password", "")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Ce nom d'utilisateur existe deja.")
            return redirect("utilisateurs_liste")

        u = User.objects.create_user(username=username, password=password)
        u.first_name = prenom
        u.last_name = nom
        u.role = role
        u.telephone = tel
        if role == "admin":
            u.is_staff = True
        u.save()
        messages.success(request, f"Utilisateur {u.get_full_name()} cree.")
    return redirect("utilisateurs_liste")


@admin_required
def utilisateur_modifier(request, pk):
    u = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        new_username = request.POST.get("username", "").strip()
        if not new_username:
            messages.error(request, "L'identifiant de connexion ne peut pas être vide.")
            return redirect("utilisateurs_liste")
        elif new_username != u.username:
            if User.objects.filter(username=new_username).exclude(pk=u.pk).exists():
                messages.error(request, f"L'identifiant '{new_username}' est déjà utilisé par un autre compte.")
                return redirect("utilisateurs_liste")
            u.username = new_username

        u.first_name = request.POST.get("first_name", u.first_name).strip()
        u.last_name = request.POST.get("last_name", u.last_name).strip()
        u.role = request.POST.get("role", u.role)
        u.telephone = request.POST.get("telephone", u.telephone).strip()
        password = request.POST.get("password", "")
        if password:
            u.set_password(password)
        u.is_staff = (u.role == "admin")
        u.save()
        messages.success(request, f"Utilisateur {u.get_full_name() or u.username} modifié avec succès.")
    return redirect("utilisateurs_liste")


@admin_required
def utilisateur_activer(request, pk):
    if request.method == "POST":
        u = get_object_or_404(User, pk=pk)
        u.actif = True
        u.is_active = True
        u.save()
        messages.success(request, f"{u.get_full_name()} active.")
    return redirect("utilisateurs_liste")


@admin_required
def utilisateur_desactiver(request, pk):
    if request.method == "POST":
        u = get_object_or_404(User, pk=pk)
        if u == request.user:
            messages.error(request, "Vous ne pouvez pas vous desactiver vous-meme.")
        else:
            u.actif = False
            u.is_active = False
            u.save()
            messages.success(request, f"{u.get_full_name()} desactive.")
    return redirect("utilisateurs_liste")


@admin_required
def utilisateur_supprimer(request, pk):
    if request.method == "POST":
        u = get_object_or_404(User, pk=pk)
        if u == request.user:
            messages.error(request, "Impossible de supprimer votre propre compte.")
        else:
            nom = u.get_full_name()
            u.delete()
            messages.success(request, f"Utilisateur {nom} supprime.")
    return redirect("utilisateurs_liste")


from .models import ConfigurationEntreprise

@admin_required
def configuration(request):
    from decimal import Decimal, InvalidOperation
    config = ConfigurationEntreprise.get()
    if request.method == "POST":
        config.nom = request.POST.get("nom", config.nom)
        config.slogan = request.POST.get("slogan", config.slogan)
        config.id_national = request.POST.get("id_national", "")
        config.rccm = request.POST.get("rccm", "")
        config.numero_rc = request.POST.get("numero_rc", "")
        config.numero_impot = request.POST.get("numero_impot", "")
        config.adresse = request.POST.get("adresse", "")
        config.ville = request.POST.get("ville", "")
        config.telephone = request.POST.get("telephone", "")
        config.telephone2 = request.POST.get("telephone2", "")
        config.email = request.POST.get("email", "")
        config.site_web = request.POST.get("site_web", "")

        raw_taux = (request.POST.get("taux_change") or "").replace(" ", "").replace(",", ".").strip()
        if raw_taux:
            try:
                taux = Decimal(raw_taux)
                if taux <= 0:
                    raise InvalidOperation()
                config.taux_change = taux
            except (InvalidOperation, ValueError):
                messages.error(request, "Veuillez saisir un taux de change valide supérieur à 0.")
                return redirect("configuration")

        if request.POST.get("supprimer_logo") == "1":
            config.logo = None
        elif "logo" in request.FILES:
            config.logo = request.FILES["logo"]
        config.save()
        messages.success(request, "Paramètres de la scierie enregistrés avec succès.")
        return redirect("configuration")
    return render(request, "accounts/configuration.html", {
        "config": config,
        "taux_change_input": f"{config.taux_change or Decimal('2850'):.2f}",
    })
