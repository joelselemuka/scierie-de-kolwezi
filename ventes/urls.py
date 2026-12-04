from django.urls import path
from . import views
from accounts import views as accounts_views

urlpatterns = [
    path("", accounts_views.dashboard_admin, name="dashboard_admin"),
    path("dashboard/", accounts_views.dashboard_admin, name="dashboard_admin_alt"),
    path("ventes/nouvelle/", views.nouvelle_vente, name="nouvelle_vente"),
    path("ventes/valider/", views.vente_valider, name="vente_valider"),
    path("ventes/cloture/", views.cloture_journaliere, name="cloture_journaliere"),
    path("ventes/clotures/", views.clotures_liste, name="clotures_liste"),
    path("ventes/clotures/<int:pk>/rapport/", views.cloture_rapport, name="cloture_rapport"),
    path("ventes/clotures/<int:pk>/valider/", views.cloture_valider_admin, name="cloture_valider_admin"),
    path("ventes/clotures/<int:pk>/rouvrir/", views.cloture_rouvrir, name="cloture_rouvrir"),
    path("ventes/tableau-de-bord/", views.tableau_de_bord_ventes, name="ventes_tableau_de_bord"),
    path("ventes/historique/", views.historique_ventes, name="historique_ventes"),
    path("ventes/liste/", views.historique_ventes, name="ventes_historique"),
    path("ventes/<int:pk>/", views.detail_vente, name="detail_vente"),
    path("ventes/<int:pk>/supprimer/", views.vente_supprimer, name="vente_supprimer"),
    path("ventes/<int:pk>/ticket/", views.ticket_vente, name="ticket_vente"),
    path("api/tarifs/", views.api_tarifs_client, name="api_tarifs"),
    path("offline/", views.offline, name="offline"),
]
