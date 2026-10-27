from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import User


class ConnexionForm(AuthenticationForm):
    username = forms.CharField(
        label="Identifiant",
        widget=forms.TextInput(attrs={"placeholder": "alice.martin", "autofocus": True}),
    )
    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={"placeholder": "••••••••"}),
    )
    remember_me = forms.BooleanField(required=False, label="Mémoriser mon identifiant")


class UserCreateForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "role", "telephone"]


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "telephone", "actif"]
