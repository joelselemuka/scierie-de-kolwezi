from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrateur"
        VENDEUR = "vendeur", "Vendeur"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VENDEUR)
    telephone = models.CharField(max_length=20, blank=True)
    actif = models.BooleanField(default=True)
    derniere_connexion_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"

    @property
    def est_admin(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def est_vendeur(self):
        return self.role == self.Role.VENDEUR

    @property
    def initiales(self):
        parts = self.get_full_name().split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return self.username[:2].upper()

    def __str__(self):
        return self.get_full_name() or self.username


class ConfigurationEntreprise(models.Model):
    """Parametres de l'entreprise - singleton."""

    # Identite
    nom = models.CharField(max_length=200, default="La Scierie")
    slogan = models.CharField(max_length=300, blank=True, default="Gestion professionnelle de scierie")
    logo = models.ImageField(upload_to="logos/", null=True, blank=True)

    # Identifiants legaux
    id_national = models.CharField("ID National", max_length=100, blank=True)
    rccm = models.CharField("RCCM", max_length=100, blank=True)
    numero_rc = models.CharField("Numero RC", max_length=100, blank=True)
    numero_impot = models.CharField("Numero impot", max_length=100, blank=True)

    # Contact & localisation
    adresse = models.TextField(blank=True)
    ville = models.CharField(max_length=100, blank=True)
    telephone = models.CharField(max_length=50, blank=True)
    telephone2 = models.CharField("Tel. secondaire", max_length=50, blank=True)
    email = models.EmailField(blank=True)
    site_web = models.URLField(blank=True)

    # Preferences
    monnaie = models.CharField(max_length=10, default="FCFA")
    taux_change = models.DecimalField(
        "Taux de change (1 USD en CDF)",
        max_digits=12,
        decimal_places=2,
        default=2850,
    )
    exercice_debut = models.PositiveSmallIntegerField("Mois debut exercice", default=1)

    class Meta:
        verbose_name = "Configuration entreprise"

    def __str__(self):
        return self.nom

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
