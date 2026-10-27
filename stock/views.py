from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .models import StockProduit, MouvementStock
from catalogue.models import Produit
from accounts.decorators import admin_required


@login_required
def stock_liste(request):
    from decimal import Decimal
    from django.core.paginator import Paginator
    from catalogue.models import Produit

    # S'assurer que tous les produits actifs possèdent une fiche de stock
    for p in Produit.objects.filter(actif=True):
        StockProduit.objects.get_or_create(produit=p, defaults={"quantite": Decimal("0"), "seuil_alerte": Decimal("10")})

    all_stocks = StockProduit.objects.select_related("produit").filter(produit__actif=True).order_by("produit__categorie", "produit__ordre", "produit__nom")
    alertes = [s for s in all_stocks if s.est_bas]
    produits = Produit.objects.filter(actif=True).order_by("categorie", "ordre", "nom")

    # Pagination des fiches de stock (10 par page)
    paginator = Paginator(all_stocks, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "stock/liste.html", {
        "stocks": page_obj,
        "page_obj": page_obj,
        "alertes": alertes,
        "produits": produits,
    })


@login_required
@admin_required
def mouvements_liste(request):
    import datetime
    from django.core.paginator import Paginator

    qs = MouvementStock.objects.select_related("produit", "auteur").order_by("-created_at")

    produit_id = request.GET.get("produit", "")
    date_str = request.GET.get("date", "")
    type_mv = request.GET.get("type", "")

    if produit_id:
        qs = qs.filter(produit_id=produit_id)
    if date_str:
        try:
            d = datetime.date.fromisoformat(date_str)
            qs = qs.filter(created_at__date=d)
        except ValueError:
            pass
    if type_mv:
        qs = qs.filter(type_mouvement=type_mv)

    produits = Produit.objects.filter(actif=True).order_by("categorie", "ordre", "nom")

    paginator = Paginator(qs, 20)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "stock/mouvements_liste.html", {
        "mouvements": page_obj,
        "page_obj": page_obj,
        "produits": produits,
        "filtre_produit": produit_id,
        "filtre_date": date_str,
        "filtre_type": type_mv,
        "total_mouvements": paginator.count,
    })


@login_required
@admin_required
def mouvement_creer(request):
    from .forms import MouvementForm
    form = MouvementForm(request.POST or None)
    if form.is_valid():
        mouvement = form.save(commit=False)
        mouvement.auteur = request.user
        mouvement.save()
        messages.success(request, f"Mouvement de stock ({mouvement.get_type_mouvement_display()}) enregistré avec succès.")
        return redirect("stock_liste")
    return render(request, "stock/mouvement_form.html", {"form": form})



@login_required
@admin_required
@require_POST
def mouvement_rapide(request, pk):
    """AJAX: entrée ou sortie rapide depuis le catalogue."""
    from decimal import Decimal
    produit = get_object_or_404(Produit, pk=pk)
    type_mv = request.POST.get("type_mouvement", "entree")
    try:
        qte_raw = str(request.POST.get("quantite", "0")).replace(",", ".")
        qte = Decimal(qte_raw)
    except Exception:
        qte = Decimal("0")
    note = request.POST.get("note", "").strip()

    if qte <= Decimal("0"):
        return JsonResponse({"ok": False, "error": "Quantité invalide."}, status=400)

    if type_mv not in ("entree", "sortie", "ajustement"):
        return JsonResponse({"ok": False, "error": "Type invalide."}, status=400)

    # Vérifier stock disponible avant sortie
    if type_mv == "sortie":
        stock = StockProduit.objects.filter(produit=produit).first()
        stock_actuel = stock.quantite if stock else Decimal("0")
        if qte > stock_actuel:
            return JsonResponse({
                "ok": False,
                "error": f"Stock insuffisant : {stock_actuel} disponible(s)."
            }, status=400)

    mv = MouvementStock.objects.create(
        produit=produit,
        type_mouvement=type_mv,
        quantite=qte,
        note=note,
        auteur=request.user,
    )
    stock, _ = StockProduit.objects.get_or_create(produit=produit)
    return JsonResponse({
        "ok": True,
        "stock": float(stock.quantite),
        "produit_pk": pk,
        "type": type_mv,
    })



@login_required
def api_stock_produit(request, pk):
    """API: retourne le stock actuel d'un produit."""
    try:
        stock = StockProduit.objects.get(produit_id=pk)
        return JsonResponse({"stock": float(stock.quantite), "seuil": float(stock.seuil_alerte)})
    except StockProduit.DoesNotExist:
        return JsonResponse({"stock": 0, "seuil": 0})
