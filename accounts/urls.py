from django.urls import path
from . import views

urlpatterns = [
    path("connexion/", views.connexion, name="connexion"),
    path("deconnexion/", views.deconnexion, name="deconnexion"),
    path("deconexion/", views.deconnexion),
    path("utilisateurs/", views.utilisateurs_liste, name="utilisateurs_liste"),
    path("utilisateurs/creer/", views.utilisateur_creer, name="utilisateur_creer"),
    path("utilisateurs/<int:pk>/modifier/", views.utilisateur_modifier, name="utilisateur_modifier"),
    path("utilisateurs/<int:pk>/activer/", views.utilisateur_activer, name="utilisateur_activer"),
    path("utilisateurs/<int:pk>/desactiver/", views.utilisateur_desactiver, name="utilisateur_desactiver"),
    path("utilisateurs/<int:pk>/supprimer/", views.utilisateur_supprimer, name="utilisateur_supprimer"),
    path("configuration/", views.configuration, name="configuration"),
]
