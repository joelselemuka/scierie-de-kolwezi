from django.urls import path
from . import views

urlpatterns = [
    path("", views.stock_liste, name="stock_liste"),
    path("mouvements/", views.mouvements_liste, name="mouvements_liste"),
    path("mouvement/", views.mouvement_creer, name="mouvement_creer"),
    path("mouvement/<int:pk>/rapide/", views.mouvement_rapide, name="mouvement_rapide"),
    path("api/<int:pk>/", views.api_stock_produit, name="api_stock_produit"),
]
