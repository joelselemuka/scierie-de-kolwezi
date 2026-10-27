from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Depense(models.Model):
    """Demande de depense soumise par un vendeur, validee par l'admin."""
    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        APPROUVEE = "approuvee", "Approuvee"
        REFUSEE = "refusee", "Refusee"

    class TypeDepense(models.TextChoices):
        SORTIES  = "sorties",  "Sorties"
        DEPENSES = "depenses", "D\u00e9penses"

    reference = models.CharField(max_length=20, unique=True, editable=False)
    auteur = models.ForeignKey(User, on_delete=models.PROTECT, related_name="depenses")
    type_depense = models.CharField(
        max_length=20, choices=TypeDepense.choices, default=TypeDepense.DEPENSES,
        verbose_name="Type"
    )
    note = models.TextField(blank=True, verbose_name="Note / d\u00e9tail")
    date = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=15, choices=Statut.choices, default=Statut.EN_ATTENTE)
    montant_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    approuvee_par = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="depenses_approuvees"
    )
    approuvee_at = models.DateTimeField(null=True, blank=True)
    motif_refus = models.TextField(blank=True)

    class Meta:
        ordering = ["-date"]
        verbose_name = "Depense"
        verbose_name_plural = "Depenses"

    def save(self, *args, **kwargs):
        if not self.reference:
            last = Depense.objects.order_by("-id").first()
            num = (last.id + 1) if last else 1
            self.reference = f"D-{num:03d}"
        super().save(*args, **kwargs)

    def recalculer_total(self):
        from django.db.models import Sum
        r = self.lignes.aggregate(t=Sum("montant"))
        self.montant_total = r["t"] or 0
        self.save(update_fields=["montant_total"])

    def __str__(self):
        return f"{self.reference} - {self.get_type_depense_display()}"


class LigneDepense(models.Model):
    depense = models.ForeignKey(Depense, on_delete=models.CASCADE, related_name="lignes")
    motif = models.CharField(max_length=200)
    montant = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.motif}: {self.montant}"


class EntreeCaisse(models.Model):
    """Entree d'argent hors-vente (sciage, location, autres)."""
    class Motif(models.TextChoices):
        SCIAGE = "sciage", "Sciage"
        VENTE_CHARGES = "vente_charges", "Vente charges"
        LOCATIONS = "locations", "Locations"
        AUTRES = "autres", "Autres"

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        EN_ATTENTE = "en_attente", "En attente"
        VALIDEE = "validee", "Validee"
        REFUSEE = "refusee", "Refusee"

    reference = models.CharField(max_length=20, unique=True, editable=False)
    auteur = models.ForeignKey(User, on_delete=models.PROTECT)
    motif = models.CharField(max_length=20, choices=Motif.choices)
    motif_detail = models.CharField(max_length=200, blank=True)
    montant = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.TextField(blank=True)
    date = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=15, choices=Statut.choices, default=Statut.EN_ATTENTE)
    validee = models.BooleanField(default=False)
    validee_par = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="entrees_validees"
    )
    motif_refus = models.TextField(blank=True)

    class Meta:
        ordering = ["-date"]
        verbose_name = "Entree de caisse"
        verbose_name_plural = "Entrees de caisse"

    def save(self, *args, **kwargs):
        if not self.reference:
            last = EntreeCaisse.objects.order_by("-id").first()
            num = (last.id + 1) if last else 1
            self.reference = f"E-{num:03d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_motif_display()} - {self.montant}"


class EcheanceRecurrente(models.Model):
    """Taxe, impot, dette avec cycle de rappel."""
    class Cycle(models.TextChoices):
        MENSUEL = "mensuel", "Mensuel"
        ANNUEL = "annuel", "Annuel"

    class TypeEcheance(models.TextChoices):
        TAXES = "taxes", "Taxes"
        IMPOTS = "impots", "Impots"
        DETTES = "dettes", "Dettes"
        AUTRES = "autres", "Autres"

    libelle = models.CharField(max_length=200)
    type_echeance = models.CharField(
        max_length=20, choices=TypeEcheance.choices, default=TypeEcheance.TAXES
    )
    montant = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    cycle = models.CharField(max_length=10, choices=Cycle.choices)
    prochaine_echeance = models.DateField()
    note = models.TextField(blank=True)
    actif = models.BooleanField(default=True)
    responsable = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="echeances"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["prochaine_echeance"]
        verbose_name = "Echeance recurrente"
        verbose_name_plural = "Echeances recurrentes"

    def __str__(self):
        return f"{self.libelle} - {self.prochaine_echeance}"

    @property
    def jours_restants(self):
        import datetime
        return (self.prochaine_echeance - datetime.date.today()).days

    @property
    def est_urgente(self):
        jr = self.jours_restants
        return 0 <= jr <= 3

    @property
    def est_en_retard(self):
        return self.jours_restants < 0

    @property
    def dernier_paiement(self):
        return self.paiements.order_by("-date_paiement").first()

    @property
    def statut_affichage(self):
        p = self.dernier_paiement
        if p:
            if self.cycle == self.Cycle.MENSUEL:
                if (p.date_paiement.year == self.prochaine_echeance.year
                        and p.date_paiement.month == self.prochaine_echeance.month):
                    return "payee"
            else:
                if p.date_paiement.year == self.prochaine_echeance.year:
                    return "payee"
        jr = self.jours_restants
        if jr < 0:
            return "en_retard"
        elif jr <= 3:
            return "a_regler"
        return "ok"

    def avancer_echeance(self):
        d = self.prochaine_echeance
        if self.cycle == self.Cycle.MENSUEL:
            m, y = d.month + 1, d.year
            if m > 12:
                m, y = 1, y + 1
            self.prochaine_echeance = d.replace(year=y, month=m)
        else:
            self.prochaine_echeance = d.replace(year=d.year + 1)
        self.save()


class PaiementEcheance(models.Model):
    """Enregistrement d'un paiement pour une echeance."""
    echeance = models.ForeignKey(
        EcheanceRecurrente, on_delete=models.CASCADE, related_name="paiements"
    )
    montant = models.DecimalField(max_digits=12, decimal_places=2)
    date_paiement = models.DateField()
    note = models.TextField(blank=True)
    enregistre_par = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_paiement"]
        verbose_name = "Paiement echeance"
        verbose_name_plural = "Paiements echeances"

    def __str__(self):
        return f"{self.echeance.libelle} - {self.date_paiement} - {self.montant}"
