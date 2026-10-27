from django import forms
from .models import MouvementStock


class MouvementForm(forms.ModelForm):
    class Meta:
        model = MouvementStock
        fields = ["produit", "type_mouvement", "quantite", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 2})}
