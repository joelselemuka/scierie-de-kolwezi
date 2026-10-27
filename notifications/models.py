from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Notification(models.Model):
    class Type(models.TextChoices):
        INFO = "info", "Info"
        ALERTE = "alerte", "Alerte"
        URGENCE = "urgence", "Urgence"

    destinataire = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    type_notif = models.CharField(max_length=10, choices=Type.choices, default=Type.INFO)
    titre = models.CharField(max_length=200)
    message = models.TextField()
    lue = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    lien = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Notification"

    def __str__(self):
        return f"[{self.type_notif}] {self.titre}"
