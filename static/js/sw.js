const CACHE_NAME = 'oln-v1';
const STATIC_ASSETS = [
    '/',
    '/music/',
    '/static/images/musicmobilebck.png',
    '/static/mobile/images/scrollcontainer.svg',
    // Add more critical images from music.html
];

self.addEventListener('install', (event) => {
    event.waitUntil(
        caches.open(CACHE_NAME).then((cache) => {
            return cache.addAll(STATIC_ASSETS);
        })
    );
});

self.addEventListener('fetch', (event) => {
    const url = new URL(event.request.url);

    // HTML pages → Stale While Revalidate
    if (event.request.destination === 'document' || url.pathname === '/music/') {
        event.respondWith(
            caches.match(event.request).then((cachedResponse) => {
                const networkFetch = fetch(event.request).then((networkResponse) => {
                    const responseClone = networkResponse.clone();
                    caches.open(CACHE_NAME).then((cache) => {
                        cache.put(event.request, responseClone);
                    });
                    return networkResponse;
                }).catch(() => cachedResponse); // offline fallback

                return cachedResponse || networkFetch;
            })
        );
        return;
    }

    // Static assets → Cache First
    event.respondWith(
        caches.match(event.request).then((cachedResponse) => {
            return cachedResponse || fetch(event.request);
        })
    );
});