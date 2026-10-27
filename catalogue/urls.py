from django.urls import path
from . import views

urlpatterns = [
    path("", views.catalogue_liste, name="catalogue_liste"),
    path("creer/", views.produit_creer, name="produit_creer"),
    path("creer/categorie/", views.produit_creer, name="categorie_creer"),
    path("<int:pk>/modifier/", views.produit_modifier, name="produit_modifier"),
    path("<int:pk>/supprimer/", views.produit_supprimer, name="produit_supprimer"),
    path("api/produits/", views.api_produits_categorie, name="api_produits_categorie"),
]
