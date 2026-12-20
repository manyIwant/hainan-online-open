// Native PWA registration is preserved. No fetch proxy or deletion of unrelated origin caches.
self.addEventListener('install', event => event.waitUntil(self.skipWaiting()))
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()))
