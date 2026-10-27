from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required

from .models import Produit, Tarif, CategorieVente, UniteVente
from clients.models import Client
from accounts.decorators import admin_required

PROFILS = [
    ("fidele", "Fidele"),
    ("detail", "Detail"),
    ("gros", "Gros"),
]


@admin_required
def catalogue_liste(request):
    produits = Produit.objects.filter(actif=True).prefetch_related("tarifs").order_by(
        "categorie", "ordre", "nom"
    )
    # Stocks par produit
    from stock.models import StockProduit
    stocks_qs = StockProduit.objects.select_related("produit").all()
    stocks_map = {s.produit_id: s for s in stocks_qs}

    ctx = {
        "produits": produits,
        "categories": CategorieVente.choices,
        "profils": PROFILS,
        "unites": UniteVente.choices,
        "stocks_map": stocks_map,
    }
    return render(request, "catalogue/liste.html", ctx)


@admin_required
def produit_creer(request):
    if request.method == "POST":
        categorie = request.POST.get("categorie")
        nom = request.POST.get("nom", "").strip()
        unite = request.POST.get("unite", "piece")
        ordre = int(request.POST.get("ordre", 0) or 0)

        p = Produit.objects.create(
            categorie=categorie, nom=nom, unite=unite, ordre=ordre
        )

        for profil, _ in PROFILS:
            prix_str = request.POST.get(f"prix_{profil}", "").replace(",", ".")
            if prix_str:
                try:
                    Tarif.objects.create(produit=p, profil_tarifaire=profil, prix_unitaire=float(prix_str))
                except Exception:
                    pass
        messages.success(request, f"Produit '{nom}' cree.")
    return redirect("catalogue_liste")


@admin_required
def produit_modifier(request, pk):
    p = get_object_or_404(Produit, pk=pk)
    if request.method == "POST":
        p.nom = request.POST.get("nom", p.nom)
        p.unite = request.POST.get("unite", p.unite)
        p.ordre = int(request.POST.get("ordre", p.ordre) or p.ordre)
        p.save()

        for profil, _ in PROFILS:
            prix_str = request.POST.get(f"prix_{profil}", "").replace(",", ".")
            if prix_str:
                Tarif.objects.update_or_create(
                    produit=p,
                    profil_tarifaire=profil,
                    defaults={"prix_unitaire": float(prix_str), "actif": True},
                )
        messages.success(request, f"Produit '{p.nom}' modifie.")
    return redirect("catalogue_liste")


@admin_required
def produit_supprimer(request, pk):
    if request.method == "POST":
        p = get_object_or_404(Produit, pk=pk)
        nom = p.nom
        p.actif = False
        p.save()
        messages.success(request, f"Produit '{nom}' desactive.")
    return redirect("catalogue_liste")


@login_required
def api_produits_categorie(request):
    cat = request.GET.get("categorie", "")
    profil = request.GET.get("profil", "detail")
    produits = Produit.objects.filter(actif=True, categorie=cat).prefetch_related("tarifs")
    result = []
    for p in produits:
        t = p.tarifs.filter(profil_tarifaire=profil, actif=True).first()
        result.append({
            "id": p.id,
            "nom": p.nom,
            "unite": p.unite,
            "prix": float(t.prix_unitaire) if t else 0,
        })
    return JsonResponse({"produits": result, "profil": profil})
