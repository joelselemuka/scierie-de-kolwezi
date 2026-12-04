from django.utils import timezone
from django.db.models import Sum


def global_context(request):
    ctx = {}

    try:
        from accounts.models import ConfigurationEntreprise
        ctx["config_entreprise"] = ConfigurationEntreprise.get()
    except Exception:
        pass

    if not request.user.is_authenticated:
        return ctx

    try:
        from finances.models import EcheanceRecurrente, Depense
        ctx["alertes_urgentes"] = [
            e for e in EcheanceRecurrente.objects.filter(actif=True)
            if e.statut_affichage in ("a_regler", "en_retard")
        ]

        if request.user.est_admin:
            ctx["pending_depenses_count"] = Depense.objects.filter(statut="en_attente").count()

        if request.user.est_vendeur:
            today = timezone.now().date()
            from ventes.models import Vente
            from finances.models import EntreeCaisse
            ctx["ventes_today_amount"] = (
                Vente.objects.filter(vendeur=request.user, statut="validee", validee_at__date=today)
                .aggregate(t=Sum("montant_total"))["t"] or 0
            )
            ctx["ventes_today_count"] = Vente.objects.filter(
                vendeur=request.user, statut="validee", validee_at__date=today
            ).count()
            ctx["entrees_today_amount"] = (
                EntreeCaisse.objects.filter(auteur=request.user, statut="validee", date__date=today)
                .aggregate(t=Sum("montant"))["t"] or 0
            )
            ctx["depenses_today_amount"] = (
                Depense.objects.filter(
                    auteur=request.user, statut="approuvee", approuvee_at__date=today
                ).aggregate(t=Sum("montant_total"))["t"] or 0
            )
            ctx["solde_today"] = (
                ctx["ventes_today_amount"]
                + ctx["entrees_today_amount"]
                - ctx["depenses_today_amount"]
            )
    except Exception:
        pass

    try:
        from accounts.models import ConfigurationEntreprise
        ctx["config_entreprise"] = ConfigurationEntreprise.get()
    except Exception:
        pass

    return ctx
