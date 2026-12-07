/* ================================================================
   app.js — Sciellerie
   - Enregistrement du Service Worker
   - Indicateur online / offline + barre d'opérations en attente
   - File de synchronisation hors ligne & mauvaise connexion (localStorage)
   - Timeout réseau sur requêtes lentes + relance automatique
   - Toast notifications & Installation PWA
   ================================================================ */

/* ── 1. Service Worker & Pré-chargement hors ligne ── */
function warmOfflinePages(reg) {
  if (!navigator.onLine || !document.body) return;
  const isVendeur = document.body.classList.contains('has-vendeur-topbar');
  const isAdmin = document.body.classList.contains('has-admin-sidebar');
  if (!isVendeur && !isAdmin) return;
  try {
    const lastWarm = Number(sessionStorage.getItem('sc_last_warm') || 0);
    if (Date.now() - lastWarm < 120000) return;
    sessionStorage.setItem('sc_last_warm', String(Date.now()));
  } catch {}
  const urls = isAdmin
    ? ['/dashboard/', '/ventes/historique/', '/clients/', '/finances/depenses/', '/finances/entrees/', '/catalogue/', '/rapports/']
    : ['/ventes/nouvelle/', '/ventes/historique/', '/ventes/cloture/', '/finances/depenses/', '/finances/entrees/'];
  const target = (reg && reg.active) || navigator.serviceWorker.controller;
  if (target) {
    target.postMessage({ type: 'WARM_PAGES', urls: urls });
  }
}

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/' })
      .then(reg => {
        if (reg.update) reg.update().catch(() => {});
        navigator.serviceWorker.addEventListener('message', handleSWMessage);
        if ('sync' in reg) {
          window.__swReg = reg;
        }
        warmOfflinePages(reg);
        navigator.serviceWorker.ready.then(readyReg => warmOfflinePages(readyReg));
      })
      .catch(err => console.warn('[SW] echec enregistrement:', err));
  });
}

/* ── 1b. Navigation application (Précédent / Suivant + Raccourcis clavier) ── */
window.scGoBack = function(fallbackUrl) {
  if (window.history.length > 1) {
    window.history.back();
  } else {
    window.location.href = fallbackUrl || '/';
  }
};

window.scGoForward = function() {
  window.history.forward();
};

document.addEventListener('keydown', (e) => {
  if (e.altKey && e.key === 'ArrowLeft') {
    e.preventDefault();
    window.scGoBack('/');
  } else if (e.altKey && e.key === 'ArrowRight') {
    e.preventDefault();
    window.scGoForward();
  }
});

/* ── 2. Helper CSRF & Sérialisation propre ── */
function getCookie(name) {
  const v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
  return v ? decodeURIComponent(v.pop()) : '';
}

function serializeToUrlEncoded(data) {
  const params = new URLSearchParams();
  if (!data) return '';
  if (typeof data === 'string') {
    const raw = new URLSearchParams(data);
    for (const [k, v] of raw.entries()) {
      if (k !== 'csrfmiddlewaretoken') params.append(k, v);
    }
    return params.toString();
  }
  if (data instanceof URLSearchParams) {
    for (const [k, v] of data.entries()) {
      if (k !== 'csrfmiddlewaretoken') params.append(k, v);
    }
    return params.toString();
  }
  if (data instanceof FormData) {
    for (const [k, v] of data.entries()) {
      if (k !== 'csrfmiddlewaretoken' && typeof v === 'string') {
        params.append(k, v);
      }
    }
    return params.toString();
  }
  Object.keys(data).forEach(k => {
    if (k !== 'csrfmiddlewaretoken' && data[k] !== undefined && data[k] !== null) {
      params.append(k, String(data[k]));
    }
  });
  return params.toString();
}

async function fetchWithTimeout(url, options, timeoutMs) {
  const ms = timeoutMs || 12000;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    const opts = Object.assign({}, options, { signal: controller.signal });
    return await fetch(url, opts);
  } finally {
    clearTimeout(timer);
  }
}

/* ── 3. File d'attente POST hors ligne & relance auto ── */
const QUEUE_KEY = 'sc_offline_queue';
let _syncInProgress = false;

function getQueue() {
  try {
    const parsed = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]');
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function setQueue(q) {
  try {
    localStorage.setItem(QUEUE_KEY, JSON.stringify(q));
  } catch {}
  renderPendingSyncBar();
  window.dispatchEvent(new CustomEvent('sc:queuechange', { detail: { count: q.length } }));
}

function enqueueRequest(payload) {
  if (!payload || !payload.url) return;
  const q = getQueue();
  const cleanBody = serializeToUrlEncoded(payload.body || '');
  q.push({
    id: payload.id || (Date.now() + '-' + Math.random().toString(36).slice(2, 7)),
    url: payload.url,
    body: cleanBody,
    label: payload.label || 'Opération enregistrée hors ligne',
    createdAt: payload.createdAt || new Date().toISOString(),
  });
  setQueue(q);

  if (window.__swReg && 'sync' in window.__swReg) {
    window.__swReg.sync.register('bg-sync-queue').catch(() => {});
  }
}

function enqueueOfflineAction(url, data, label) {
  enqueueRequest({
    url: url,
    body: data,
    label: label || 'Opération en attente',
  });
}

async function syncOfflineQueue(manual) {
  if (_syncInProgress) return;
  const q = getQueue();
  if (!q.length) {
    if (manual) showToast('Tout est déjà synchronisé.', 'success');
    return;
  }
  if (!navigator.onLine) {
    if (manual) showToast('Pas de connexion internet pour le moment.', 'warning');
    return;
  }

  _syncInProgress = true;
  renderPendingSyncBar(true);

  const remaining = [];
  let sentCount = 0;
  let rejectedMessages = [];

  for (const item of q) {
    try {
      const csrf = getCookie('csrftoken');
      const bodyParams = new URLSearchParams(item.body || '');
      if (csrf && !bodyParams.has('csrfmiddlewaretoken')) {
        bodyParams.set('csrfmiddlewaretoken', csrf);
      }

      const r = await fetchWithTimeout(item.url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
          'X-Requested-With': 'XMLHttpRequest',
          'X-CSRFToken': csrf,
        },
        body: bodyParams.toString(),
        credentials: 'include',
      }, 15000);

      if (r.status === 202) {
        // Intercepté encore hors-ligne par le Service Worker
        remaining.push(item);
      } else if (r.ok || (r.status >= 300 && r.status < 400)) {
        sentCount++;
      } else if (r.status === 400) {
        // Erreur métier définitive (ex: journée déjà clôturée) : ne pas bloquer la file indéfiniment
        let errTxt = item.label;
        try {
          const j = await r.json();
          if (j && j.error) errTxt = item.label + ' : ' + j.error;
        } catch {}
        rejectedMessages.push(errTxt);
      } else {
        // 403 / 5xx / 429 -> réessayer plus tard
        remaining.push(item);
      }
    } catch {
      remaining.push(item);
    }
  }

  setQueue(remaining);
  _syncInProgress = false;
  renderPendingSyncBar(false);

  if (sentCount > 0 && remaining.length === 0) {
    showToast(
      sentCount > 1
        ? `${sentCount} opérations envoyées avec succès !`
        : 'Opération envoyée avec succès !',
      'success'
    );
  } else if (sentCount > 0) {
    showToast(`${sentCount} envoyée(s), ${remaining.length} encore en attente.`, 'warning');
  } else if (manual && remaining.length > 0) {
    showToast('Connexion trop instable — nouvel essai automatique bientôt.', 'warning');
  }

  rejectedMessages.forEach(msg => showToast(msg, 'error'));
}

function handleSWMessage(event) {
  const { type, payload } = event.data || {};
  if (type === 'OFFLINE_POST_QUEUED') enqueueRequest(payload);
  if (type === 'SW_SYNC_REQUESTED')   syncOfflineQueue(false);
}

/* ── 4. Indicateur Online / Offline + Barre d'opérations en attente ── */
function ensureSyncBar() {
  let bar = document.getElementById('sc-sync-bar');
  if (bar) return bar;
  bar = document.createElement('div');
  bar.id = 'sc-sync-bar';
  bar.setAttribute('aria-live', 'polite');
  Object.assign(bar.style, {
    position: 'fixed',
    bottom: window.innerWidth <= 768 ? '66px' : '12px',
    left: '50%',
    transform: 'translateX(-50%)',
    zIndex: '99950',
    display: 'none',
    alignItems: 'center',
    gap: '10px',
    flexWrap: 'wrap',
    padding: '9px 14px',
    borderRadius: '10px',
    fontSize: '0.78rem',
    fontWeight: '700',
    maxWidth: 'calc(100vw - 24px)',
    boxShadow: '0 8px 24px rgba(15, 23, 42, 0.25)',
    fontFamily: "var(--font, 'DM Sans', system-ui, sans-serif)",
  });
  document.body.appendChild(bar);
  return bar;
}

function renderPendingSyncBar(syncing) {
  if (!document.body) return;
  const q = getQueue();
  const bar = ensureSyncBar();

  if (!navigator.onLine) {
    bar.style.display = 'flex';
    bar.style.background = '#991b1b';
    bar.style.color = '#ffffff';
    bar.innerHTML = '';
    const txt = document.createElement('span');
    txt.textContent = q.length > 0
      ? `Hors ligne · ${q.length} opération${q.length > 1 ? 's' : ''} gardée${q.length > 1 ? 's' : ''} sur l'appareil`
      : 'Hors ligne · Vos ventes seront gardées sur cet appareil';
    bar.appendChild(txt);
    return;
  }

  if (q.length > 0) {
    bar.style.display = 'flex';
    bar.style.background = '#1e3a8a';
    bar.style.color = '#ffffff';
    bar.innerHTML = '';
    const txt = document.createElement('span');
    txt.textContent = syncing
      ? `Envoi en cours (${q.length})...`
      : `${q.length} opération${q.length > 1 ? 's' : ''} en attente d'envoi`;
    bar.appendChild(txt);

    if (!syncing) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = 'Envoyer maintenant';
      Object.assign(btn.style, {
        background: '#ffffff',
        color: '#1d4ed8',
        border: 'none',
        borderRadius: '6px',
        padding: '4px 10px',
        fontSize: '0.74rem',
        fontWeight: '800',
        cursor: 'pointer',
      });
      btn.onclick = () => syncOfflineQueue(true);
      bar.appendChild(btn);
    }
    return;
  }

  bar.style.display = 'none';
}

(function initNetworkIndicator() {
  function onOnline() {
    renderPendingSyncBar(false);
    const q = getQueue();
    if (q.length > 0) {
      syncOfflineQueue(false);
    } else {
      showToast('Connexion rétablie.', 'success');
    }
  }

  function onOffline() {
    renderPendingSyncBar(false);
  }

  window.addEventListener('online', onOnline);
  window.addEventListener('offline', onOffline);

  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && navigator.onLine && getQueue().length > 0) {
      syncOfflineQueue(false);
    }
  });

  document.addEventListener('DOMContentLoaded', () => {
    renderPendingSyncBar(false);
    if (navigator.onLine && getQueue().length > 0) {
      setTimeout(() => syncOfflineQueue(false), 1200);
    }
  });

  // Nouvel essai automatique toutes les 30s en cas de mauvaise connexion intermittente
  setInterval(() => {
    if (navigator.onLine && getQueue().length > 0) {
      syncOfflineQueue(false);
    }
  }, 30000);
})();

/* ── 5. Toast notifications ── */
function showToast(msg, type) {
  type = type || 'success';
  const stack = document.querySelector('.toast-stack') || createToastStack();
  const el = document.createElement('div');
  const cls = type === 'error' ? 'toast--error' : type === 'warning' ? 'toast--warning' : 'toast--success';
  el.className = 'toast ' + cls;
  el.innerHTML = '<span class="toast-text">' + escapeHtml(msg) + '</span>'
    + '<button class="toast-close" onclick="this.parentElement.remove()">'
    + '<svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">'
    + '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button>';
  stack.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

function createToastStack() {
  const s = document.createElement('div');
  s.className = 'toast-stack';
  document.body.appendChild(s);
  return s;
}

function escapeHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

/* ── 6. HTMX : interception hors ligne ── */
document.addEventListener('DOMContentLoaded', () => {
  document.body.addEventListener('htmx:sendError', function() {
    showToast('Connexion impossible. Vérifiez le réseau ou réessayez.', 'warning');
  });

  document.querySelectorAll('.django-message').forEach(el => {
    showToast(el.dataset.msg, el.dataset.type);
    el.remove();
  });
});

/* ── 7. PWA : Installation "Install as App" ── */
(function initPwaInstall() {
  let deferredPrompt = null;

  function isStandalone() {
    return window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
  }

  function isIosSafari() {
    const ua = window.navigator.userAgent || '';
    return /iPad|iPhone|iPod/.test(ua) && !window.MSStream;
  }

  function toggleInstallButtons(visible) {
    document.querySelectorAll('[data-pwa-install]').forEach(btn => {
      btn.style.display = visible ? 'inline-flex' : 'none';
    });
  }

  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    if (!isStandalone()) toggleInstallButtons(true);
  });

  window.addEventListener('appinstalled', () => {
    deferredPrompt = null;
    toggleInstallButtons(false);
    showToast('Application installée sur votre appareil.', 'success');
  });

  document.addEventListener('DOMContentLoaded', () => {
    const standalone = isStandalone();
    document.documentElement.classList.toggle('is-pwa-standalone', standalone);
    if (standalone) {
      toggleInstallButtons(false);
    } else if (isIosSafari()) {
      toggleInstallButtons(true);
    }
  });

  window.triggerPwaInstall = async function() {
    if (deferredPrompt) {
      deferredPrompt.prompt();
      const choice = await deferredPrompt.userChoice;
      if (choice && choice.outcome === 'accepted') {
        toggleInstallButtons(false);
      }
      deferredPrompt = null;
    } else if (isIosSafari() && !isStandalone()) {
      showToast("Sur iPhone/iPad : appuyez sur Partager puis « Sur l'écran d'accueil ».", 'info');
    } else {
      showToast("Utilisez l'icône d'installation dans la barre d'adresse du navigateur.", 'info');
    }
  };
})();
