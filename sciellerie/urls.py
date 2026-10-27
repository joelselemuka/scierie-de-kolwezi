from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView
from django.http import JsonResponse, HttpResponse
from django.templatetags.static import static as static_url
import os


def serve_sw(request):
    """Sert sw.js depuis /sw.js avec le bon Content-Type et scope."""
    sw_path = os.path.join(settings.BASE_DIR, 'static', 'js', 'sw.js')
    try:
        with open(sw_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except FileNotFoundError:
        content = '// service worker not found'
    return HttpResponse(
        content,
        content_type='application/javascript',
        headers={'Service-Worker-Allowed': '/'},
    )


def manifest_json(request):
    """Manifest PWA dynamique."""
    from accounts.models import ConfigurationEntreprise
    try:
        cfg = ConfigurationEntreprise.get()
        name = cfg.nom if cfg else 'La Scierie'
        short = (cfg.nom[:12] if cfg else 'Scierie')
    except Exception:
        name, short = 'La Scierie', 'Scierie'

    manifest = {
        'name': name,
        'short_name': short,
        'description': 'Gestion professionnelle de scierie',
        'start_url': '/',
        'display': 'standalone',
        'background_color': '#f5f3ef',
        'theme_color': '#1e3a2f',
        'orientation': 'portrait-primary',
        'icons': [
            {'src': '/static/img/icon-192.png', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any maskable'},
            {'src': '/static/img/icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any maskable'},
        ],
        'shortcuts': [
            {'name': 'Nouvelle vente', 'url': '/ventes/nouvelle/', 'description': 'Enregistrer une vente'},
        ],
    }
    return JsonResponse(manifest)


urlpatterns = [
    path('sw.js',         serve_sw,       name='service_worker'),
    path('manifest.json', manifest_json,  name='manifest_json'),
    path('offline/',      TemplateView.as_view(template_name='offline.html'), name='offline'),
    path('admin/',        admin.site.urls),
    path('',              include('ventes.urls')),
    path('',              include('accounts.urls')),
    path('clients/',      include('clients.urls')),
    path('catalogue/',    include('catalogue.urls')),
    path('stock/',        include('stock.urls')),
    path('finances/',     include('finances.urls')),
    path('rapports/',     include('rapports.urls')),
    path('notifications/', include('notifications.urls')),
]

from django.views.static import serve
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]
