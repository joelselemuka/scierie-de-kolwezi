from django import forms
from django.forms import inlineformset_factory
from .models import Depense, LigneDepense, EntreeCaisse, EcheanceRecurrente


class DepenseForm(forms.ModelForm):
    class Meta:
        model = Depense
        fields = ["type_depense", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 2, "placeholder": "D\u00e9tails suppl\u00e9mentaires (optionnel)..."})}


LigneDepenseFormSet = inlineformset_factory(
    Depense, LigneDepense,
    fields=["motif", "montant"],
    extra=3, can_delete=True,
    widgets={"montant": forms.NumberInput(attrs={"step": "0.01"})}
)


class EntreeForm(forms.ModelForm):
    class Meta:
        model = EntreeCaisse
        fields = ["motif", "motif_detail", "montant", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 2})}


class EcheanceForm(forms.ModelForm):
    class Meta:
        model = EcheanceRecurrente
        fields = ["libelle", "montant", "cycle", "prochaine_echeance", "note", "actif"]
        widgets = {
            "prochaine_echeance": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 2}),
        }
