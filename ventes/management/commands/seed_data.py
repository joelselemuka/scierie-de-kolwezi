"""Commande pour créer des données de démonstration."""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from clients.models import Client
from catalogue.models import Produit, Tarif, CategorieVente, UniteVente
from ventes.models import Vente, LigneVente
from finances.models import EcheanceRecurrente
from django.utils import timezone
import datetime
import decimal

User = get_user_model()


class Command(BaseCommand):
    help = "Crée des données de démonstration."

    def handle(self, *args, **kwargs):
        self.stdout.write("Création des données de démonstration...")

        # Superuser admin
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(
                username="admin", password="admin123",
                first_name="Sophie", last_name="Bernard",
                role="admin"
            )
            self.stdout.write("  Admin créé: admin / admin123")

        # Vendeurs
        vendeur1, _ = User.objects.get_or_create(
            username="alice.martin",
            defaults={"first_name": "Alice", "last_name": "Martin", "role": "vendeur"}
        )
        vendeur1.set_password("vendeur123")
        vendeur1.save()

        vendeur2, _ = User.objects.get_or_create(
            username="karim.diallo",
            defaults={"first_name": "Karim", "last_name": "Diallo", "role": "vendeur"}
        )
        vendeur2.set_password("vendeur123")
        vendeur2.save()

        # Clients
        clients_data = [
            ("Menuiserie Laurent", "fidele", "0612345678"),
            ("Bâtir & Bois", "gros", "0698765432"),
            ("Atelier Moreau", "detail", "0611223344"),
            ("Charpente Pro", "fidele", "0655443322"),
        ]
        clients = []
        for nom, profil, tel in clients_data:
            c, _ = Client.objects.get_or_create(nom=nom, defaults={"profil_tarifaire": profil, "telephone": tel})
            clients.append(c)

        # Produits & tarifs
        produits_data = [
            (CategorieVente.DIMENSION_FIXE, "4×8", UniteVente.PIECE,   [(8, 10, 12), (6, 8, 10)]),
            (CategorieVente.DIMENSION_FIXE, "5×5", UniteVente.PIECE,   [(9, 11, 13), (7, 9, 11)]),
            (CategorieVente.DIMENSION_FIXE, "2×20", UniteVente.PIECE,  [(12, 15, 18), (10, 13, 15)]),
            (CategorieVente.DIMENSION_FIXE, "2×15", UniteVente.PIECE,  [(10, 13, 15), (8, 11, 13)]),
            (CategorieVente.VOLUGES, "Voluges standard", UniteVente.CHARGE, [(45, 55, 65), (40, 50, 60)]),
            (CategorieVente.DECHETS, "Déchets", UniteVente.CHARGE, [(15, 20, 25), (12, 18, 22)]),
            (CategorieVente.DEUXIEME, "Deuxième – bonne qualité", UniteVente.PIECE, [(5, 7, 9), (4, 6, 8)]),
            (CategorieVente.DEUXIEME, "Deuxième – qualité mixte", UniteVente.PIECE, [(3, 5, 7), (2, 4, 6)]),
            (CategorieVente.RELAVES, "Relaves", UniteVente.CHARGE, [(30, 40, 50), (25, 35, 45)]),
            (CategorieVente.SPECIAL, "Commande spéciale", UniteVente.PIECE, [(20, 25, 30), (18, 22, 28)]),
        ]

        produits = []
        profils = ["fidele", "detail", "gros"]
        for i, (cat, nom, unite, tarifs_sets) in enumerate(produits_data):
            p, _ = Produit.objects.get_or_create(
                categorie=cat, nom=nom,
                defaults={"unite": unite, "ordre": i}
            )
            tarif_row = tarifs_sets[0]
            for j, profil in enumerate(profils):
                Tarif.objects.get_or_create(
                    produit=p, profil_tarifaire=profil,
                    defaults={"prix_unitaire": decimal.Decimal(str(tarif_row[j]))}
                )
            produits.append(p)

        # Echéances
        ech_data = [
            ("Taxe foncière", 500000, "annuel", 30),
            ("Impôt DGI", 150000, "mensuel", 3),
            ("Assurance atelier", 80000, "annuel", 60),
        ]
        for libelle, montant, cycle, jours in ech_data:
            d = timezone.now().date() + datetime.timedelta(days=jours)
            EcheanceRecurrente.objects.get_or_create(
                libelle=libelle,
                defaults={"montant": montant, "cycle": cycle, "prochaine_echeance": d}
            )

        self.stdout.write(self.style.SUCCESS("Données de démonstration créées avec succès!"))
        self.stdout.write("  Connexion admin: admin / admin123")
        self.stdout.write("  Connexion vendeur: alice.martin / vendeur123")
