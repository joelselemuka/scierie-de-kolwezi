from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum, Count
from .models import Client
from accounts.decorators import admin_required


@login_required
def clients_liste(request):
    filtre_q = request.GET.get("q", "")
    filtre_profil = request.GET.get("profil", "")
    tri = request.GET.get("tri", "derniere_vente")
    
    clients = Client.objects.filter(actif=True).annotate(
        ventes_validees=Count("ventes", filter=Q(ventes__statut="validee")),
        montant_valide=Sum("ventes__montant_total", filter=Q(ventes__statut="validee"))
    )
    if filtre_q:
        clients = clients.filter(Q(nom__icontains=filtre_q) | Q(telephone__icontains=filtre_q))
    if filtre_profil:
        clients = clients.filter(profil_tarifaire=filtre_profil)

    # Attach derniere_vente
    for c in clients:
        last_v = c.ventes.filter(statut="validee").order_by("-created_at").first()
        c.derniere_vente_date = (last_v.validee_at or last_v.created_at) if last_v else None

    if tri == "derniere_vente":
        clients = sorted(clients, key=lambda c: c.derniere_vente_date or c.created_at, reverse=True)
    elif tri == "nom":
        clients = sorted(clients, key=lambda c: c.nom.lower())

    nb_fidele = Client.objects.filter(actif=True, profil_tarifaire="fidele").count()
    nb_detail = Client.objects.filter(actif=True, profil_tarifaire="detail").count()
    nb_gros = Client.objects.filter(actif=True, profil_tarifaire="gros").count()

    fidele_names = " · ".join(Client.objects.filter(actif=True, profil_tarifaire="fidele").values_list("nom", flat=True)[:2]) or "—"
    detail_names = " · ".join(Client.objects.filter(actif=True, profil_tarifaire="detail").values_list("nom", flat=True)[:2]) or "—"
    gros_names = " · ".join(Client.objects.filter(actif=True, profil_tarifaire="gros").values_list("nom", flat=True)[:2]) or "—"

    ctx = {
        "clients": clients,
        "filtre_q": filtre_q,
        "filtre_profil": filtre_profil,
        "filtre_tri": tri,
        "profils": Client.ProfilTarifaire.choices,
        "nb_fidele": nb_fidele,
        "nb_detail": nb_detail,
        "nb_gros": nb_gros,
        "fidele_names": fidele_names,
        "detail_names": detail_names,
        "gros_names": gros_names,
    }

    if request.htmx:
        return render(request, "clients/partials/table.html", ctx)
    return render(request, "clients/clients_liste.html", ctx)


@login_required
def client_detail(request, pk):
    client = get_object_or_404(Client, pk=pk)
    from ventes.models import Vente
    ventes = Vente.objects.filter(client=client).order_by("-created_at")[:10]
    return render(request, "clients/detail.html", {"client": client, "ventes": ventes})


@admin_required
def client_creer(request):
    if request.method == "POST":
        nom = request.POST.get("nom", "").strip()
        telephone = request.POST.get("telephone", "")
        profil_tarifaire = request.POST.get("profil_tarifaire", "detail")
        adresse = request.POST.get("adresse", "")
        note = request.POST.get("note", "")

        if not nom:
            messages.error(request, "Le nom est requis.")
            return redirect("clients_liste")

        c = Client.objects.create(
            nom=nom, telephone=telephone, profil_tarifaire=profil_tarifaire,
            adresse=adresse, note=note
        )
        messages.success(request, f"Client {c.nom} cree.")
        return redirect("clients_liste")
    return redirect("clients_liste")


@admin_required
def client_modifier(request, pk):
    client = get_object_or_404(Client, pk=pk)
    if request.method == "POST":
        client.nom = request.POST.get("nom", client.nom)
        client.telephone = request.POST.get("telephone", client.telephone)
        client.profil_tarifaire = request.POST.get("profil_tarifaire", client.profil_tarifaire)
        client.adresse = request.POST.get("adresse", client.adresse)
        client.note = request.POST.get("note", client.note)
        client.save()
        messages.success(request, f"Client {client.nom} modifie.")
    return redirect("clients_liste")


@admin_required
def client_supprimer(request, pk):
    if request.method == "POST":
        c = get_object_or_404(Client, pk=pk)
        nom = c.nom
        c.actif = False
        c.save()
        messages.success(request, f"Client {nom} desactive.")
    return redirect("clients_liste")


@login_required
def client_recherche_htmx(request):
    q = request.GET.get("q", "")
    clients = Client.objects.filter(nom__icontains=q, actif=True)[:10] if q else []
    return render(request, "clients/partials/recherche_resultats.html", {"clients": clients})


@login_required
def client_creer_htmx(request):
    """Crée un client via HTMX depuis le POS, retourne une option HTML sélectionnée."""
    if request.method == "POST":
        nom = request.POST.get("nom", "").strip()
        telephone = request.POST.get("telephone", "").strip()
        profil = request.POST.get("profil_tarifaire", "detail")
        from django.http import HttpResponse
        if not nom:
            return HttpResponse(
                '<option value="">Nom requis</option>',
                content_type="text/html"
            )
        c = Client.objects.create(nom=nom, telephone=telephone, profil_tarifaire=profil)
        # Retourne le fragment option prêt à être inséré dans le select#client-select
        return HttpResponse(
            f'<option value="{c.pk}" selected data-profil="{c.profil_tarifaire}">{c.nom}</option>',
            content_type="text/html"
        )
    from django.http import HttpResponse
    return HttpResponse("", status=405)

