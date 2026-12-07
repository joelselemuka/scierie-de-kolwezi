/**
 * SERVICE WORKER — Sciellerie PWA v4 (Résilient aux connexions instables)
 * - Cache adaptatif pour assets statiques & pages clés (Caisse / Connexion)
 * - Timeout court (6s) sur requêtes réseau pour éviter les blocages sur 2G/3G
 * - File d'attente hors-ligne propre pour formulaires URL-encodés et requêtes AJAX
 */

const APP_VERSION  = 'sciellerie-v21';
const STATIC_CACHE = `${APP_VERSION}-static`;
const PAGES_CACHE  = `${APP_VERSION}-pages`;
const SYNC_TAG     = 'bg-sync-queue';

const STATIC_ASSETS = [
  '/static/css/app.css?v=20261207d',
  '/static/js/app.js?v=20261207d',
  '/static/js/htmx.min.js',
  '/static/js/alpine.min.js',
  '/app-icon/192.png',
  '/favicon.ico',
  '/offline/',
];

const CDN_ASSETS = [
  'https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400..700;1,9..40,400..700&family=Outfit:wght@600;700;800&display=swap',
  'https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js',
];

const SHELL_PAGES = [
  '/',
  '/connexion/',
  '/ventes/nouvelle/',
  '/ventes/historique/',
  '/ventes/cloture/',
  '/finances/depenses/',
  '/finances/entrees/',
];

async function toCleanCachedResponse(res) {
  if (!res || !res.redirected) return res;
  const buf = await res.clone().arrayBuffer();
  return new Response(buf, {
    status: res.status,
    statusText: res.statusText,
    headers: new Headers(res.headers),
  });
}

async function cachePageResponse(cache, cacheKey, res) {
  if (!res || !res.ok) return;
  const keyStr = typeof cacheKey === 'string' ? cacheKey : cacheKey.url;
  const reqPath = new URL(keyStr, self.location.origin).pathname;
  if (reqPath !== '/connexion/' && res.url && res.url.includes('/connexion/')) {
    return;
  }
  const cleanRes = await toCleanCachedResponse(res.clone());
  await cache.put(cacheKey, cleanRes.clone());
  await cache.put(reqPath, cleanRes);
}

function fetchWithTimeout(request, ms) {
  // IMPORTANT : pour mode === 'navigate', ne JAMAIS reconstruire Request avec { signal } ou redirect:'follow'
  // sinon Chrome rejette les redirections 302 (/deconnexion/, /connexion/, /) avec ERR_FAILED ("Ce site est inaccessible").
  if (request && typeof request === 'object' && request.mode === 'navigate') {
    return Promise.race([
      fetch(request),
      new Promise((_, reject) => setTimeout(() => reject(new Error('timeout')), ms || 7000)),
    ]);
  }
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), ms || 6000);
  return fetch(request, { signal: controller.signal }).finally(() => clearTimeout(id));
}

/* INSTALL — rapide et résilient sur connexion mobile lente (ne bloque JAMAIS l'installation PWA) */
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const sc = await caches.open(STATIC_CACHE);
    await Promise.allSettled(STATIC_ASSETS.map(url =>
      fetchWithTimeout(url, 5500)
        .then(r => { if (r.ok) return sc.put(url, r); })
        .catch(() => {})
    ));
  })().then(() => self.skipWaiting()));
});

/* ACTIVATE — nettoie les anciens caches et réchauffe pages & CDN en arrière-plan */
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(
      keys.filter(k => k !== STATIC_CACHE && k !== PAGES_CACHE).map(k => caches.delete(k))
    );
    await self.clients.claim();

    // Pré-chargement non bloquant après activation
    caches.open(STATIC_CACHE).then(sc => {
      CDN_ASSETS.forEach(url => {
        fetchWithTimeout(url, 7000).then(r => { if (r.ok) sc.put(url, r); }).catch(() => {});
      });
    }).catch(() => {});

    caches.open(PAGES_CACHE).then(pc => {
      SHELL_PAGES.forEach(url => {
        fetchWithTimeout(new Request(url, { credentials: 'include', redirect: 'follow' }), 7000)
          .then(r => cachePageResponse(pc, url, r))
          .catch(() => {});
      });
    }).catch(() => {});
  })());
});

function isStaticAsset(url) {
  return url.pathname.startsWith('/static/') ||
    url.pathname.startsWith('/app-icon/') ||
    ['fonts.googleapis.com','fonts.gstatic.com','unpkg.com','cdn.jsdelivr.net'].includes(url.hostname);
}

function isHTML(request) {
  return request.headers.get('Accept')?.includes('text/html');
}

async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;
  try {
    const r = await fetchWithTimeout(request, 8000);
    if (r.ok) (await caches.open(STATIC_CACHE)).put(request, r.clone());
    return r;
  } catch {
    return new Response('Ressource hors ligne.', { status: 503 });
  }
}

async function networkFirstPage(request) {
  const url = new URL(request.url);
  try {
    const r = await fetchWithTimeout(request, 7000);
    if (r.ok && r.type === 'basic' && !r.redirected) {
      const pc = await caches.open(PAGES_CACHE);
      await cachePageResponse(pc, request, r.clone());
    }
    return r;
  } catch {
    const pc = await caches.open(PAGES_CACHE);
    const exact = await pc.match(request);
    if (exact) return exact;

    const noQuery = await pc.match(request, { ignoreSearch: true });
    if (noQuery) return noQuery;

    const byPath = await pc.match(url.pathname, { ignoreSearch: true });
    if (byPath) return byPath;

    if (url.pathname === '/connexion/' || url.pathname === '/deconnexion/' || url.pathname === '/deconexion/') {
      const loginCached = (await pc.match('/connexion/', { ignoreSearch: true }))
        || (await caches.match('/connexion/', { ignoreSearch: true }));
      if (loginCached) return loginCached;
    }

    if (url.pathname === '/' || url.pathname === '/dashboard/') {
      const posCached = (await pc.match('/ventes/nouvelle/', { ignoreSearch: true }))
        || (await pc.match('/dashboard/', { ignoreSearch: true }));
      if (posCached) return posCached;
    }

    return (await pc.match('/ventes/nouvelle/', { ignoreSearch: true })) ||
           (await caches.match('/offline/')) ||
           offlineFallback();
  }
}

async function networkFirst(request) {
  try {
    const r = await fetchWithTimeout(request, 6500);
    if (r.ok) {
      const targetCache = request.url.includes('/static/') ? STATIC_CACHE : PAGES_CACHE;
      (await caches.open(targetCache)).put(request, r.clone());
    }
    return r;
  } catch {
    return (await caches.match(request)) || new Response('Hors ligne.', { status: 503 });
  }
}

async function handlePost(request) {
  const url = new URL(request.url);
  // Ne jamais mettre en file d'attente hors-ligne la connexion/déconnexion
  if (url.pathname.startsWith('/connexion') || url.pathname.startsWith('/deconnexion') || url.pathname.startsWith('/deconexion')) {
    try {
      return await fetchWithTimeout(request, 12000);
    } catch {
      return (await caches.match('/offline/')) || offlineFallback();
    }
  }
  const cloned = request.clone();
  try {
    return await fetchWithTimeout(request, 12000);
  } catch {
    if (cloned.headers.get('X-SC-Client-Queue') === '1') {
      return Response.error();
    }
    const contentType = cloned.headers.get('Content-Type') || '';
    const isUrlEncoded = contentType.includes('application/x-www-form-urlencoded');
    const expectsJson = (cloned.headers.get('X-Requested-With') === 'XMLHttpRequest')
      || (cloned.headers.get('Accept') || '').includes('application/json');

    let queued = false;
    if (isUrlEncoded) {
      const body = await cloned.text();
      const msg = {
        url: cloned.url,
        method: 'POST',
        body: body,
        label: 'Enregistrement hors ligne',
        createdAt: new Date().toISOString(),
      };
      const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
      clients.forEach(c => c.postMessage({ type: 'OFFLINE_POST_QUEUED', payload: msg }));
      queued = clients.length > 0;
    }

    if (expectsJson) {
      return new Response(
        JSON.stringify({
          offline: true,
          queued: queued,
          msg: 'Connexion coupée — enregistré sur votre appareil pour envoi automatique.',
        }),
        { status: 202, headers: { 'Content-Type': 'application/json' } }
      );
    }

    return new Response(
      `<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Enregistré hors ligne</title>
<style>body{font-family:system-ui,sans-serif;background:#f3f6fb;color:#0f172a;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:20px}
.box{max-width:440px;text-align:center}.badge{display:inline-block;background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:4px 12px;border-radius:99px;font-size:12px;font-weight:700;margin-bottom:14px}
h1{font-size:1.4rem;margin:0 0 10px}p{color:#475569;font-size:.92rem;line-height:1.5;margin:0 0 22px}
a{display:inline-block;background:#1d4ed8;color:#fff;padding:10px 22px;border-radius:8px;text-decoration:none;font-weight:700;font-size:.9rem}</style></head>
<body><div class="box"><div class="badge">Hors connexion</div>
<h1>Enregistr&eacute; sur cet appareil</h1>
<p>La connexion internet est absente ou trop faible. Vos donn&eacute;es seront envoy&eacute;es d&egrave;s que le r&eacute;seau revient.</p>
<a href="/">Retour &agrave; la caisse</a></div></body></html>`,
      { status: 202, headers: { 'Content-Type': 'text/html;charset=utf-8' } }
    );
  }
}

function offlineFallback() {
  return new Response(
    `<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Mode hors ligne</title>
<style>*{box-sizing:border-box;margin:0;padding:0}body{font-family:system-ui,-apple-system,sans-serif;background:#f3f6fb;color:#0f172a;display:flex;align-items:center;justify-content:center;min-height:100vh;padding:20px}.box{max-width:440px;width:100%;text-align:center}.pill{display:inline-block;background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:4px 12px;border-radius:99px;font-size:12px;font-weight:700;margin-bottom:14px}h1{font-size:1.45rem;font-weight:800;margin:0 0 10px}p{font-size:.9rem;color:#475569;line-height:1.6;margin-bottom:22px}.actions{display:flex;gap:10px;justify-content:center;flex-wrap:wrap}a,button{background:#1d4ed8;color:#fff;padding:10px 18px;border-radius:8px;font-size:.86rem;font-weight:700;text-decoration:none;border:none;cursor:pointer;display:inline-flex;align-items:center;justify-content:center}.btn-sec{background:#ffffff;color:#0f172a;border:1px solid #cbd5e1}</style>
</head><body><div class="box">
<div class="pill">Mode hors connexion</div>
<h1>R&eacute;seau momentan&eacute;ment indisponible</h1>
<p>Cette page n'a pas encore &eacute;t&eacute; ouverte sur cet appareil. Revenez &agrave; la caisse ou r&eacute;essayez d&egrave;s que le r&eacute;seau revient.</p>
<div class="actions">
<a href="/ventes/nouvelle/">Ouvrir la caisse</a>
<button type="button" class="btn-sec" onclick="if(history.length>1){history.back()}else{location.href='/'}">&larr; Pr&eacute;c&eacute;dent</button>
<button type="button" class="btn-sec" onclick="location.reload()">R&eacute;essayer</button>
</div></div></body></html>`,
    { status: 200, headers: { 'Content-Type': 'text/html;charset=utf-8' } }
  );
}

/* FETCH */
self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);
  if (!url.protocol.startsWith('http')) return;
  if (url.pathname === '/manifest.json') return;
  if (request.method === 'POST') { event.respondWith(handlePost(request)); return; }
  if (url.pathname.startsWith('/static/css/') || url.pathname.startsWith('/static/js/')) {
    event.respondWith(networkFirst(request));
    return;
  }
  if (isStaticAsset(url)) { event.respondWith(cacheFirst(request)); return; }
  if (isHTML(request))      { event.respondWith(networkFirstPage(request)); return; }
  event.respondWith(networkFirst(request));
});

/* MESSAGES & BACKGROUND SYNC */
self.addEventListener('message', event => {
  const data = event.data || {};
  if (data.type === 'SKIP_WAITING') {
    self.skipWaiting();
    return;
  }
  if (data.type === 'WARM_PAGES' && Array.isArray(data.urls)) {
    event.waitUntil((async () => {
      const pc = await caches.open(PAGES_CACHE);
      await Promise.allSettled(data.urls.map(u =>
        fetchWithTimeout(new Request(u, { credentials: 'include', redirect: 'follow' }), 7000)
          .then(r => cachePageResponse(pc, u, r))
          .catch(() => {})
      ));
    })());
  }
});

self.addEventListener('sync', event => {
  if (event.tag === SYNC_TAG) {
    event.waitUntil(
      self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(clients =>
        clients.forEach(c => c.postMessage({ type: 'SW_SYNC_REQUESTED' }))
      )
    );
  }
});
