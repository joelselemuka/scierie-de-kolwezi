from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import render
from django.template import loader
from django.views.generic import TemplateView
from django.http import JsonResponse, HttpResponse, Http404
from urllib.parse import quote
import hashlib
import io
import os


def _get_db_logo_version():
    try:
        from accounts.models import ConfigurationEntreprise
        cfg = ConfigurationEntreprise.get()
        if cfg and cfg.logo and cfg.logo.name:
            return hashlib.md5(cfg.logo.name.encode('utf-8')).hexdigest()[:10]
    except Exception:
        pass
    return 'default'


def _build_icon_from_db(size, fmt='PNG'):
    """Génère une icône carrée depuis ConfigurationEntreprise.logo (ou repli static)."""
    try:
        from accounts.models import ConfigurationEntreprise
        from PIL import Image, ImageOps

        cfg = ConfigurationEntreprise.get()
        if cfg and cfg.logo:
            with cfg.logo.open('rb') as f:
                img = Image.open(f)
                img.load()
                if img.mode != 'RGBA':
                    img = img.convert('RGBA')
                resampling = getattr(Image, 'Resampling', Image).LANCZOS
                contained = ImageOps.contain(img, (size, size), resampling)
                canvas = Image.new('RGBA', (size, size), (0, 0, 0, 0))
                offset = ((size - contained.width) // 2, (size - contained.height) // 2)
                canvas.paste(contained, offset, contained)
                buf = io.BytesIO()
                if fmt == 'ICO':
                    canvas.save(buf, format='ICO', sizes=[(16, 16), (32, 32), (48, 48)])
                else:
                    canvas.save(buf, format='PNG', optimize=True)
                return buf.getvalue()
    except Exception:
        pass

    fallback_name = 'favicon.ico' if fmt == 'ICO' else ('icon-512.png' if size >= 512 else 'icon-192.png')
    fallback_path = os.path.join(settings.BASE_DIR, 'static', 'icons', fallback_name)
    try:
        with open(fallback_path, 'rb') as f:
            return f.read()
    except FileNotFoundError:
        return b''


def serve_favicon(request):
    """Sert /favicon.ico généré dynamiquement depuis le logo en base."""
    data = _build_icon_from_db(64, fmt='ICO')
    return HttpResponse(
        data,
        content_type='image/x-icon',
        headers={'Cache-Control': 'no-cache, must-revalidate'},
    )


def serve_app_icon(request, size):
    """Sert /app-icon/<size>.png généré dynamiquement depuis le logo en base."""
    if size not in (32, 180, 192, 512):
        raise Http404
    data = _build_icon_from_db(size, fmt='PNG')
    return HttpResponse(
        data,
        content_type='image/png',
        headers={'Cache-Control': 'no-cache, must-revalidate'},
    )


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
    """Manifest PWA dynamique utilisant le nom et le logo enregistrés en base."""
    from accounts.models import ConfigurationEntreprise
    try:
        cfg = ConfigurationEntreprise.get()
        name = cfg.nom.strip() if (cfg and cfg.nom) else 'La Scierie'
        short = (name[:12] if name else 'Scierie')
    except Exception:
        name, short = 'La Scierie', 'Scierie'

    ver = quote(_get_db_logo_version())
    icon_192 = f'/app-icon/192.png?v={ver}'
    icon_512 = f'/app-icon/512.png?v={ver}'

    manifest = {
        'id': '/',
        'name': name,
        'short_name': short,
        'description': 'Gestion professionnelle de scierie — Caisse, stock et finances',
        'start_url': '/',
        'scope': '/',
        'display': 'standalone',
        'display_override': ['standalone', 'minimal-ui'],
        'background_color': '#f3f6fb',
        'theme_color': '#1d4ed8',
        'orientation': 'any',
        'lang': 'fr',
        'categories': ['business', 'productivity'],
        'icons': [
            {'src': icon_192, 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
            {'src': icon_192, 'sizes': '192x192', 'type': 'image/png', 'purpose': 'maskable'},
            {'src': icon_512, 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
            {'src': icon_512, 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
        ],
        'shortcuts': [
            {
                'name': 'Nouvelle vente',
                'short_name': 'Vente',
                'url': '/ventes/nouvelle/',
                'description': 'Enregistrer une vente au comptoir',
                'icons': [{'src': icon_192, 'sizes': '192x192', 'type': 'image/png'}],
            },
        ],
    }
    return JsonResponse(manifest)


urlpatterns = [
    path('favicon.ico',             serve_favicon,  name='favicon_ico'),
    path('app-icon/<int:size>.png', serve_app_icon, name='app_icon'),
    path('sw.js',                   serve_sw,       name='service_worker'),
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
