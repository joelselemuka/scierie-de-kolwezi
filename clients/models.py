from django.db import models


class Client(models.Model):
    class ProfilTarifaire(models.TextChoices):
        FIDELE = "fidele", "Fidèle"
        DETAIL = "detail", "Détail"
        GROS = "gros", "Gros"

    nom = models.CharField(max_length=200)
    telephone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    adresse = models.TextField(blank=True)
    profil_tarifaire = models.CharField(
        max_length=10, choices=ProfilTarifaire.choices, default=ProfilTarifaire.DETAIL
    )
    note = models.TextField(blank=True)
    actif = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Client"
        verbose_name_plural = "Clients"
        ordering = ["nom"]

    def __str__(self):
        return self.nom

    @property
    def total_achats(self):
        from ventes.models import Vente
        from django.db.models import Sum
        total = Vente.objects.filter(
            client=self, statut=Vente.Statut.VALIDEE
        ).aggregate(total=Sum("montant_total"))["total"]
        return total or 0
