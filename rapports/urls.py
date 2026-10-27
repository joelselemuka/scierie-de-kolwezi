from django.urls import path
from . import views

urlpatterns = [
    path("", views.rapports_ventes, name="rapports_ventes"),
    path("ventes/", views.rapports_ventes, name="rapports_ventes_alt"),
    path("imprimer/", views.rapport_imprimable, name="rapport_imprimable"),
]
