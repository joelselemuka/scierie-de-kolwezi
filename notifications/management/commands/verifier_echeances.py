from django.core.management.base import BaseCommand
from notifications.tasks import verifier_echeances


class Command(BaseCommand):
    help = "Vérifie les échéances récurrentes et envoie des alertes."

    def handle(self, *args, **kwargs):
        verifier_echeances()
        self.stdout.write(self.style.SUCCESS("Vérification des échéances effectuée."))
