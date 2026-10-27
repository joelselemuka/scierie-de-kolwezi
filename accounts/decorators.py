from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"/connexion/?next={request.path}")
        if not request.user.est_admin:
            messages.error(request, "Acces reserve a l'administration.")
            return redirect("nouvelle_vente")
        return view_func(request, *args, **kwargs)
    return wrapper


def vendeur_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"/connexion/?next={request.path}")
        if request.user.est_admin:
            messages.info(request, "La saisie directe de caisse au comptoir est réservée aux vendeurs. Redirection vers l'historique des ventes.")
            return redirect("historique_ventes")
        return view_func(request, *args, **kwargs)
    return wrapper

