/**
 * SERVICE WORKER — Sciellerie PWA v3
 * Cache First pour les assets statiques
 * Network First avec fallback offline pour les pages HTML
 * Queue POST hors ligne + Background Sync
 */

const APP_VERSION  = 'sciellerie-v13';
const STATIC_CACHE = `${APP_VERSION}-static`;
const PAGES_CACHE  = `${APP_VERSION}-pages`;
const SYNC_TAG     = 'bg-sync-queue';

const STATIC_ASSETS = [
  '/static/css/app.css?v=20261204i',
  '/static/js/app.js',
  '/static/js/htmx.min.js',
  '/static/js/alpine.min.js',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  '/static/icons/favicon.ico',
  '/offline/',
];

const CDN_ASSETS = [
  'https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400..700;1,9..40,400..700&family=Outfit:wght@600;700;800&display=swap',
  'https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js',
];

const SHELL_PAGES = ['/', '/connexion/', '/ventes/nouvelle/'];

/* INSTALL */
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const sc = await caches.open(STATIC_CACHE);
    await sc.addAll(STATIC_ASSETS);

    await Promise.allSettled(CDN_ASSETS.map(url =>
      fetch(url).then(r => { if (r.ok) sc.put(url, r); }).catch(() => {})
    ));

    const pc = await caches.open(PAGES_CACHE);
    await Promise.allSettled(SHELL_PAGES.map(url =>
      fetch(url, { credentials: 'include' })
        .then(r => { if (r.ok) pc.put(url, r); })
        .catch(() => {})
    ));
  })().then(() => self.skipWaiting()));
});

/* ACTIVATE */
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(
      keys.filter(k => k !== STATIC_CACHE && k !== PAGES_CACHE).map(k => caches.delete(k))
    );
    await self.clients.claim();
  })());
});

function isStaticAsset(url) {
  return url.pathname.startsWith('/static/') ||
    ['fonts.googleapis.com','fonts.gstatic.com','unpkg.com','cdn.jsdelivr.net'].includes(url.hostname);
}

function isHTML(request) {
  return request.headers.get('Accept')?.includes('text/html');
}

async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;
  try {
    const r = await fetch(request);
    if (r.ok) (await caches.open(STATIC_CACHE)).put(request, r.clone());
    return r;
  } catch { return new Response('Asset hors ligne.', { status: 503 }); }
}

async function networkFirstPage(request) {
  try {
    const r = await fetch(request, { credentials: 'include' });
    if (r.ok) (await caches.open(PAGES_CACHE)).put(request, r.clone());
    return r;
  } catch {
    return (await caches.match(request)) ||
           (await caches.match('/offline/')) ||
           offlineFallback();
  }
}

async function networkFirst(request) {
  try {
    const r = await fetch(request);
    if (r.ok) (await caches.open(PAGES_CACHE)).put(request, r.clone());
    return r;
  } catch {
    return (await caches.match(request)) || new Response('Hors ligne.', { status: 503 });
  }
}

async function handlePost(request) {
  try { return await fetch(request.clone()); }
  catch {
    const body = await request.text();
    const queued = { url: request.url, method: 'POST', body, timestamp: Date.now() };
    (await self.clients.matchAll()).forEach(c =>
      c.postMessage({ type: 'OFFLINE_POST_QUEUED', payload: queued })
    );
    return new Response(
      JSON.stringify({ offline: true, queued: true, msg: 'Enregistre hors ligne. Synchronisation a la reconnexion.' }),
      { status: 202, headers: { 'Content-Type': 'application/json' } }
    );
  }
}

function offlineFallback() {
  return new Response(
    `<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Hors ligne</title>
<style>*{box-sizing:border-box;margin:0;padding:0}body{font-family:system-ui,sans-serif;background:#f3f6fb;display:flex;align-items:center;justify-content:center;min-height:100vh}.card{background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:48px;text-align:center;max-width:380px}h1{font-size:1.3rem;font-weight:700;color:#0f172a;margin:16px 0 8px}p{font-size:.83rem;color:#64748b;line-height:1.6;margin-bottom:22px}a{background:#1d4ed8;color:#fff;padding:10px 24px;border-radius:10px;font-size:.85rem;font-weight:600;text-decoration:none;display:inline-block}</style>
</head><body><div class="card">
<svg width="40" height="40" fill="none" stroke="#9ca3af" stroke-width="1.5" viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23"/><path d="M16.72 11.06A10.94 10.94 0 0119 12.55M5 12.55a10.94 10.94 0 015.17-2.39M10.71 5.05A16 16 0 0122.56 9M1.42 9a15.91 15.91 0 014.7-2.88M8.53 16.11a6 6 0 016.95 0M12 20h.01"/></svg>
<h1>Vous etes hors ligne</h1>
<p>Reconnectez-vous au reseau pour acceder a la scierie.</p>
<a href="/" onclick="location.reload();return false">Reessayer</a>
</div></body></html>`,
    { status: 503, headers: { 'Content-Type': 'text/html;charset=utf-8' } }
  );
}

/* FETCH */
self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);
  if (!url.protocol.startsWith('http')) return;
  if (request.method === 'POST') { event.respondWith(handlePost(request)); return; }
  if (url.pathname.startsWith('/static/css/') || url.pathname.startsWith('/static/js/')) {
    event.respondWith(networkFirst(request));
    return;
  }
  if (isStaticAsset(url))        { event.respondWith(cacheFirst(request)); return; }
  if (isHTML(request))           { event.respondWith(networkFirstPage(request)); return; }
  event.respondWith(networkFirst(request));
});

/* BACKGROUND SYNC */
self.addEventListener('sync', event => {
  if (event.tag === SYNC_TAG) {
    event.waitUntil(
      self.clients.matchAll().then(clients =>
        clients.forEach(c => c.postMessage({ type: 'SW_SYNC_REQUESTED' }))
      )
    );
  }
});
