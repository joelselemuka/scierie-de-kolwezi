from django.urls import path
from . import views

urlpatterns = [
    path("depenses/", views.depenses_liste, name="depenses_liste"),
    path("depenses/creer/", views.depense_creer, name="depense_creer"),
    path("depenses/soumettre/", views.depense_creer, name="depense_soumettre"),  # alias vendeur
    path("depenses/<int:pk>/detail/", views.depense_detail, name="depense_detail"),
    path("depenses/<int:pk>/modifier/", views.depense_modifier, name="depense_modifier"),
    path("depenses/<int:pk>/approuver/", views.depense_approuver, name="depense_approuver"),
    path("depenses/<int:pk>/refuser/", views.depense_refuser, name="depense_refuser"),
    path("depenses/<int:pk>/supprimer/", views.depense_supprimer, name="depense_supprimer"),
    path("entrees/", views.entrees_liste, name="entrees_liste"),
    path("entrees/creer/", views.entree_creer, name="entree_creer"),
    path("entrees/<int:pk>/detail/", views.entree_detail, name="entree_detail"),
    path("entrees/<int:pk>/modifier/", views.entree_modifier, name="entree_modifier"),
    path("entrees/<int:pk>/supprimer/", views.entree_supprimer, name="entree_supprimer"),
    path("echeances/", views.echeances_liste, name="echeances_liste"),
    path("echeances/creer/", views.echeance_creer, name="echeance_creer"),
    path("echeances/<int:pk>/modifier/", views.echeance_modifier, name="echeance_modifier"),
    path("echeances/<int:pk>/payer/", views.echeance_payer, name="echeance_payer"),
    path("echeances/<int:pk>/supprimer/", views.echeance_supprimer, name="echeance_supprimer"),
]

