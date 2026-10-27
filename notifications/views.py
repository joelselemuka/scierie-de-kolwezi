from django.shortcuts import redirect, get_object_or_404, render
from django.contrib.auth.decorators import login_required
from .models import Notification


@login_required
def marquer_lue(request, pk):
    notif = get_object_or_404(Notification, pk=pk, destinataire=request.user)
    notif.lue = True
    notif.save()
    if notif.lien:
        return redirect(notif.lien)
    return redirect("dashboard")


@login_required
def toutes_notifications(request):
    notifs = Notification.objects.filter(destinataire=request.user)
    return render(request, "notifications/toutes.html", {"notifs": notifs})
