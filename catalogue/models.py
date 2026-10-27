from django.db import models
from clients.models import Client


class CategorieVente(models.TextChoices):
    DIMENSION_FIXE = "dimension_fixe", "Dimensions fixes"
    VOLUGES = "voluges", "Voluges"
    DECHETS = "dechets", "Déchets"
    DEUXIEME = "deuxieme", "Deuxième"
    RELAVES = "relaves", "Relaves"
    SPECIAL = "special", "Commandes spéciales"


class UniteVente(models.TextChoices):
    PIECE = "piece", "Pièce"
    CHARGE = "charge", "Charge"
    M3 = "m3", "M³"


class Produit(models.Model):
    """Produit du catalogue (planche, bois, etc.)"""
    categorie = models.CharField(max_length=30, choices=CategorieVente.choices)
    nom = models.CharField(max_length=100)
    unite = models.CharField(max_length=10, choices=UniteVente.choices, default=UniteVente.PIECE)
    actif = models.BooleanField(default=True)
    ordre = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ordre", "categorie", "nom"]
        verbose_name = "Produit"
        verbose_name_plural = "Produits"

    def __str__(self):
        return f"{self.get_categorie_display()} – {self.nom}"

    def prix_pour_profil(self, profil):
        """Retourne le tarif actif pour un profil client donné."""
        try:
            return self.tarifs.get(profil_tarifaire=profil, actif=True)
        except Tarif.DoesNotExist:
            return None


class Tarif(models.Model):
    """Grille tarifaire d'un produit selon le profil client."""
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name="tarifs")
    profil_tarifaire = models.CharField(
        max_length=10, choices=Client.ProfilTarifaire.choices
    )
    prix_unitaire = models.DecimalField(max_digits=12, decimal_places=2)
    actif = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("produit", "profil_tarifaire")]
        verbose_name = "Tarif"
        verbose_name_plural = "Tarifs"

    def __str__(self):
        return f"{self.produit} | {self.get_profil_tarifaire_display()} = {self.prix_unitaire}"
