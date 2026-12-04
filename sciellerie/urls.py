from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import render
from django.template import loader
from django.views.generic import TemplateView, RedirectView
from django.http import JsonResponse, HttpResponse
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
        headers={
            'Service-Worker-Allowed': '/',
            'Cache-Control': 'no-cache, no-store, must-revalidate',
        },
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
        'id': '/',
        'name': name,
        'short_name': short,
        'description': 'Gestion professionnelle de scierie — Caisse, stock et finances',
        'start_url': '/',
        'scope': '/',
        'display': 'standalone',
        'background_color': '#f3f6fb',
        'theme_color': '#1d4ed8',
        'orientation': 'any',
        'lang': 'fr',
        'categories': ['business', 'productivity'],
        'icons': [
            {'src': '/static/icons/icon-192.png', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
            {'src': '/static/icons/icon-192.png', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'maskable'},
            {'src': '/static/icons/icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
            {'src': '/static/icons/icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
        ],
        'shortcuts': [
            {
                'name': 'Nouvelle vente',
                'short_name': 'Vente',
                'url': '/ventes/nouvelle/',
                'description': 'Enregistrer une vente au comptoir',
                'icons': [{'src': '/static/icons/icon-192.png', 'sizes': '192x192', 'type': 'image/png'}],
            },
        ],
    }
    return JsonResponse(manifest)


urlpatterns = [
    path('favicon.ico',   RedirectView.as_view(url='/static/icons/favicon.ico', permanent=True)),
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


def _render_error(request, template_name, status_code):
    """Affiche une page d'erreur propre sans exposer d'informations techniques."""
    try:
        return render(request, template_name, status=status_code)
    except Exception:
        try:
            html = loader.get_template(template_name).render({})
            return HttpResponse(html, status=status_code)
        except Exception:
            return HttpResponse(
                f"<h1>Erreur {status_code}</h1><p>Une erreur est survenue. <a href='/'>Retour à l'accueil</a></p>",
                status=status_code,
            )


def erreur_400(request, exception=None):
    return _render_error(request, '400.html', 400)


def erreur_403(request, exception=None):
    return _render_error(request, '403.html', 403)


def erreur_404(request, exception=None):
    return _render_error(request, '404.html', 404)


def erreur_500(request):
    return _render_error(request, '500.html', 500)


handler400 = 'sciellerie.urls.erreur_400'
handler403 = 'sciellerie.urls.erreur_403'
handler404 = 'sciellerie.urls.erreur_404'
handler500 = 'sciellerie.urls.erreur_500'
