// Keeps the page and the last forecast for places without coverage. The network always comes first.
const C = 'aurora-1';
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(['./', 'manifest.webmanifest', 'icon-192.png', 'base.json', 'poi.json', 'vendor/leaflet.js', 'vendor/leaflet.css']))); });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const key = u.origin + u.pathname;   // one copy per file, without the time in the address
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const k = r.clone(); e.waitUntil(caches.open(C).then(c => c.put(key, k))); } return r; })
    .catch(async () => (await caches.match(key)) || Response.error()));
});
