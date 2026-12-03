from django.db import models
from django.contrib.auth import get_user_model
from clients.models import Client
from catalogue.models import Produit, CategorieVente
import datetime

User = get_user_model()


class Vente(models.Model):
    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        VALIDEE = "validee", "Validée"
        ANNULEE = "annulee", "Annulée"

    reference = models.CharField(max_length=20, unique=True, editable=False)
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="ventes")
    vendeur = models.ForeignKey(User, on_delete=models.PROTECT, related_name="ventes")
    statut = models.CharField(max_length=15, choices=Statut.choices, default=Statut.BROUILLON)
    profil_tarifaire = models.CharField(max_length=10, default="detail")
    note = models.TextField(blank=True)
    montant_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    validee_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Vente"
        verbose_name_plural = "Ventes"

    def save(self, *args, **kwargs):
        if not self.reference:
            annee = datetime.date.today().year
            last = Vente.objects.filter(reference__startswith=f"V-{annee}-").order_by("-reference").first()
            if last:
                num = int(last.reference.split("-")[-1]) + 1
            else:
                num = 1001
            self.reference = f"V-{annee}-{num}"
        super().save(*args, **kwargs)

    def recalculer_total(self):
        from django.db.models import Sum, F, DecimalField, ExpressionWrapper
        result = self.lignes.aggregate(
            total=Sum(
                ExpressionWrapper(F("quantite") * F("prix_unitaire"), output_field=DecimalField())
            )
        )
        self.montant_total = result["total"] or 0
        self.save(update_fields=["montant_total"])

    def __str__(self):
        return self.reference


class LigneVente(models.Model):
    vente = models.ForeignKey(Vente, on_delete=models.CASCADE, related_name="lignes")
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT)
    # Pour commandes spéciales
    dimensions_speciales = models.CharField(max_length=100, blank=True)
    qualite = models.CharField(max_length=50, blank=True)  # pour "deuxieme"
    quantite = models.DecimalField(max_digits=10, decimal_places=2)
    prix_unitaire = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "Ligne de vente"

    @property
    def montant(self):
        return self.quantite * self.prix_unitaire

    def __str__(self):
        return f"{self.produit} x {self.quantite}"


class ClotureJournaliere(models.Model):
    """Clôture de caisse journalière effectuée par un vendeur."""
    date = models.DateField(default=datetime.date.today)
    vendeur = models.ForeignKey(User, on_delete=models.PROTECT, related_name="clotures")
    nb_ventes = models.PositiveIntegerField(default=0)
    total_ventes = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_entrees = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_depenses = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    solde_theorique = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    montant_compte = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    ecart = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    note = models.TextField(blank=True)
    cloturee_at = models.DateTimeField(auto_now_add=True)
    validee_par_admin = models.BooleanField(default=False)
    validee_at = models.DateTimeField(null=True, blank=True)
    validee_par = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="clotures_validees",
    )

    class Meta:
        unique_together = [("date", "vendeur")]
        ordering = ["-date", "-cloturee_at"]
        verbose_name = "Clôture journalière"
        verbose_name_plural = "Clôtures journalières"

    def __str__(self):
        return f"Clôture {self.vendeur} — {self.date}"
