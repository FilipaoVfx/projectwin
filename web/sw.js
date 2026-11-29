/* Service worker de Belo Life.
 * - El cascarón de la app (HTML, JS, CSS, íconos) se guarda para abrir rápido y funcionar sin conexión.
 * - /api NUNCA se guarda: saldos, propuestas y recibos siempre vienen del servidor. Sin conexión, la API falla y la app lo dice.
 * - Cada versión usa su propio caché; al activarse borra los anteriores. */
const VERSION = 'belo-life-__REVISION__';
const CASCARON = ['/', '/index.html', '/app.js', '/styles.css', '/config.js', '/manifest.webmanifest', '/offline.html',
  '/assets/favicon.svg', '/assets/icons/icon-192.png', '/assets/icons/icon-512.png', '/assets/icons/maskable-512.png', '/assets/icons/apple-touch-icon.png'];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(VERSION).then((c) => c.addAll(CASCARON)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname === '/version.json' || url.pathname === '/acceso' || url.searchParams.has('acceso')) return; // datos y acceso: siempre a la red
  if (req.mode === 'navigate') {
    // La red primero (para tener siempre la última versión); sin conexión, el cascarón guardado o la página offline.
    event.respondWith(fetch(req).then((r) => {
      if (r.ok && (r.headers.get('content-type') || '').includes('text/html') && !r.redirected) {
        const copia = r.clone();
        caches.open(VERSION).then((c) => c.put('/index.html', copia));
      }
      return r;
    }).catch(async () => (await caches.match('/index.html')) || caches.match('/offline.html')));
    return;
  }
  // Archivos estáticos: lo guardado al instante y se actualiza de fondo.
  event.respondWith(caches.open(VERSION).then(async (c) => {
    const guardado = await c.match(req);
    const red = fetch(req).then((r) => { if (r.ok && r.type === 'basic') c.put(req, r.clone()); return r; }).catch(() => guardado);
    return guardado || red;
  }));
});
