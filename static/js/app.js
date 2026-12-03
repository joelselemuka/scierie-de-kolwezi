/* ================================================================
   app.js — Sciellerie
   - Enregistrement du Service Worker
   - Indicateur online / offline
   - File de synchronisation hors ligne (localStorage)
   - Toast notifications
   ================================================================ */

/* ── 1. Service Worker ── */
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/' })
      .then(reg => {
        console.log('[SW] enregistre, scope:', reg.scope);

        /* Ecoute les messages du SW (queue offline) */
        navigator.serviceWorker.addEventListener('message', handleSWMessage);

        /* Background Sync disponible */
        if ('sync' in reg) {
          window.__swReg = reg;
        }
      })
      .catch(err => console.warn('[SW] echec enregistrement:', err));
  });
}

/* ── 2. Online / Offline indicator ── */
(function initNetworkIndicator() {
  function createBanner() {
    const b = document.createElement('div');
    b.id = 'network-banner';
    b.setAttribute('aria-live', 'polite');
    Object.assign(b.style, {
      position: 'fixed', bottom: '0', left: '0', right: '0',
      zIndex: '9999', display: 'none',
      padding: '10px 20px', textAlign: 'center',
      fontSize: '.8rem', fontWeight: '600',
      fontFamily: "'Inter', system-ui, sans-serif",
      transition: 'transform .25s',
    });
    document.body.appendChild(b);
    return b;
  }

  let banner;

  function updateStatus() {
    if (!banner) banner = createBanner();
    if (navigator.onLine) {
      banner.style.background = '#1e3a2f';
      banner.style.color       = '#fff';
      banner.textContent       = '✓ Connexion rétablie — Synchronisation en cours…';
      banner.style.display     = 'block';
      syncOfflineQueue();
      setTimeout(() => { banner.style.display = 'none'; }, 3500);
    } else {
      banner.style.background  = '#b91c1c';
      banner.style.color       = '#fff';
      banner.textContent       = '⚠ Hors ligne — Les saisies sont conservées localement.';
      banner.style.display     = 'block';
    }
  }

  window.addEventListener('online',  updateStatus);
  window.addEventListener('offline', updateStatus);

  /* Vérification initiale */
  if (!navigator.onLine) {
    window.addEventListener('DOMContentLoaded', updateStatus);
  }
})();

/* ── 3. File d'attente POST hors ligne ── */
const QUEUE_KEY = 'sc_offline_queue';

function getQueue() {
  try { return JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]'); } catch { return []; }
}
function setQueue(q) {
  try { localStorage.setItem(QUEUE_KEY, JSON.stringify(q)); } catch {}
}

function enqueueRequest(payload) {
  const q = getQueue();
  q.push(payload);
  setQueue(q);
  console.log('[Offline] Requete mise en file:', payload.url);
}

async function syncOfflineQueue() {
  const q = getQueue();
  if (!q.length) return;
  console.log('[Sync] Synchronisation de', q.length, 'requete(s) en attente…');

  const remaining = [];
  for (const item of q) {
    try {
      const r = await fetch(item.url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'X-CSRFToken': getCookie('csrftoken') },
        body: item.body,
        credentials: 'include',
      });
      if (!r.ok) remaining.push(item);
      else console.log('[Sync] OK:', item.url);
    } catch {
      remaining.push(item);
    }
  }

  setQueue(remaining);
  if (remaining.length) {
    console.warn('[Sync]', remaining.length, 'requete(s) encore en echec.');
  } else {
    showToast('Synchronisation terminée — toutes les données ont été envoyées.', 'success');
  }
}

function handleSWMessage(event) {
  const { type, payload } = event.data || {};
  if (type === 'OFFLINE_POST_QUEUED') enqueueRequest(payload);
  if (type === 'SW_SYNC_REQUESTED')   syncOfflineQueue();
}

/* ── 4. Helper CSRF ── */
function getCookie(name) {
  const v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
  return v ? v.pop() : '';
}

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
  document.body.addEventListener('htmx:sendError', function(e) {
    if (!navigator.onLine) {
      showToast('Requete conservee hors ligne. Synchronisation a la reconnexion.', 'warning');
    }
  });

  /* Afficher les messages Django existants comme toasts */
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
    if (isStandalone()) {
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
