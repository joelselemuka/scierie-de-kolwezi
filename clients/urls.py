from django.urls import path
from . import views

urlpatterns = [
    path("", views.clients_liste, name="clients_liste"),
    path("nouveau/", views.client_creer, name="client_creer"),
    path("nouveau/htmx/", views.client_creer_htmx, name="client_creer_htmx"),
    path("<int:pk>/", views.client_detail, name="client_detail"),
    path("<int:pk>/modifier/", views.client_modifier, name="client_modifier"),
    path("<int:pk>/supprimer/", views.client_supprimer, name="client_supprimer"),
    path("recherche/", views.client_recherche_htmx, name="client_recherche_htmx"),
]

