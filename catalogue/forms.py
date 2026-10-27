from django import forms
from django.forms import inlineformset_factory
from .models import Produit, Tarif


class ProduitForm(forms.ModelForm):
    class Meta:
        model = Produit
        fields = ["categorie", "nom", "unite", "actif", "ordre"]


TarifFormSet = inlineformset_factory(
    Produit, Tarif,
    fields=["profil_tarifaire", "prix_unitaire", "actif"],
    extra=3, can_delete=True
)
