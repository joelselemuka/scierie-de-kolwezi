"""
Tâche de vérification des échéances récurrentes.
À appeler quotidiennement (ex: via cron ou manage.py command).
"""
from finances.models import EcheanceRecurrente
from .models import Notification
from django.contrib.auth import get_user_model

User = get_user_model()


def verifier_echeances():
    """Envoie des notifications pour les échéances urgentes."""
    echeances_urgentes = [
        e for e in EcheanceRecurrente.objects.filter(actif=True)
        if e.est_urgente
    ]
    admins = User.objects.filter(role="admin", actif=True)

    for echeance in echeances_urgentes:
        for admin in admins:
            # Éviter les doublons
            existe = Notification.objects.filter(
                destinataire=admin,
                lien=f"/finances/echeances/",
                titre__contains=echeance.libelle,
                lue=False
            ).exists()
            if not existe:
                jours = echeance.jours_restants
                Notification.objects.create(
                    destinataire=admin,
                    type_notif=Notification.Type.URGENCE if jours <= 1 else Notification.Type.ALERTE,
                    titre=f"Échéance: {echeance.libelle}",
                    message=f"Paiement de {echeance.montant} dû dans {jours} jour(s).",
                    lien="/finances/echeances/",
                )
