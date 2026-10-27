from django.urls import path
from . import views

urlpatterns = [
    path("marquer-lue/<int:pk>/", views.marquer_lue, name="notification_marquer_lue"),
    path("toutes/", views.toutes_notifications, name="notifications_toutes"),
]
