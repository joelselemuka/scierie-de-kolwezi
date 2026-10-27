from django.db import models
from django.contrib.auth import get_user_model
from catalogue.models import Produit

User = get_user_model()


class StockProduit(models.Model):
    """Stock actuel d'un produit."""
    produit = models.OneToOneField(Produit, on_delete=models.CASCADE, related_name="stock")
    quantite = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    seuil_alerte = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Stock produit"

    @property
    def est_bas(self):
        return self.quantite <= self.seuil_alerte

    def __str__(self):
        return f"Stock {self.produit} : {self.quantite}"


class MouvementStock(models.Model):
    class Type(models.TextChoices):
        ENTREE = "entree", "Entrée"
        SORTIE = "sortie", "Sortie"
        AJUSTEMENT = "ajustement", "Ajustement"

    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, related_name="mouvements")
    type_mouvement = models.CharField(max_length=15, choices=Type.choices)
    quantite = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.TextField(blank=True)
    auteur = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Mouvement de stock"

    def save(self, *args, **kwargs):
        from decimal import Decimal
        if self.quantite is not None and not isinstance(self.quantite, Decimal):
            self.quantite = Decimal(str(self.quantite))

        super().save(*args, **kwargs)

        # Mettre à jour le stock
        stock, _ = StockProduit.objects.get_or_create(produit=self.produit)
        qte_dec = Decimal(str(self.quantite))
        current_stock = Decimal(str(stock.quantite or "0"))

        if self.type_mouvement == self.Type.ENTREE:
            stock.quantite = current_stock + qte_dec
        elif self.type_mouvement == self.Type.SORTIE:
            stock.quantite = current_stock - qte_dec
            # Ne pas permettre un stock négatif
            if stock.quantite < Decimal("0"):
                stock.quantite = Decimal("0")
        else:
            # Ajustement : valeur absolue imposée
            stock.quantite = max(qte_dec, Decimal("0"))
        stock.save()

