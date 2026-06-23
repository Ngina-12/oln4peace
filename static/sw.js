// sw.js — caches OLN backstory images after first load so repeat visits
// (and repeat scroll-throughs) are served instantly from cache, not network.

const CACHE_NAME = 'oln-backstory-v1';

self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // Only intervene for the backstory page images — leave everything else
  // (HTML, Tailwind CDN, other static assets) to the network/browser as normal.
  const isBackstoryImage =
    event.request.method === 'GET' && /\/backstory\d.*\.webp$/.test(url.pathname);

  if (!isBackstoryImage) {
    return;
  }

  event.respondWith(
    caches.open(CACHE_NAME).then((cache) =>
      cache.match(event.request).then((cachedResponse) => {
        if (cachedResponse) {
          // Already cached from a previous load — serve instantly, no network hit.
          return cachedResponse;
        }

        return fetch(event.request).then((networkResponse) => {
          if (networkResponse && networkResponse.ok) {
            cache.put(event.request, networkResponse.clone());
          }
          return networkResponse;
        });
      })
    )
  );
});
