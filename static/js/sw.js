const CACHE_NAME = 'oln-unified-v2';

// 1. Critical assets needed to make the Portal screen load instantly on repeat visits
const PORTAL_STATIC_ASSETS = [
    '/',
    '/static/mobile/images/portal.jpg',
    'https://cdnjs.cloudflare.com/ajax/libs/three.js/r134/three.min.js'
];

// Install Event: Cache immediate Portal splash screen assets
self.addEventListener('install', (event) => {
    self.skipWaiting(); // Force active activation immediately
    event.waitUntil(
        caches.open(CACHE_NAME).then((cache) => {
            return cache.addAll(PORTAL_STATIC_ASSETS);
        })
    );
});

// Activate Event: Clean up legacy caches (sw.js & sw2.js old versions)
self.addEventListener('activate', (event) => {
    event.waitUntil(
        caches.keys().then((keys) =>
            Promise.all(
                keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
            )
        )
    );
    self.clients.claim(); // Take immediate control over open tabs
});

// Fetch Event: Handles network intercepts with intelligent routing strategies
self.addEventListener('fetch', (event) => {
    const url = new URL(event.request.url);

    // Strategy A: Backstory Page WebP Images -> Cache First Pattern Matching
    const isBackstoryImage = event.request.method === 'GET' && /\/backstory\d.*\.webp$/.test(url.pathname);
    if (isBackstoryImage) {
        event.respondWith(
            caches.match(event.request).then((cachedResponse) => {
                return cachedResponse || fetch(event.request).then((networkResponse) => {
                    if (networkResponse && networkResponse.ok) {
                        caches.open(CACHE_NAME).then((cache) => cache.put(event.request, networkResponse.clone()));
                    }
                    return networkResponse;
                });
            })
        );
        return;
    }

    // Strategy B: Main HTML Pages & Documents -> Stale-While-Revalidate
    const isDocument = event.request.destination === 'document' || 
                       url.pathname === '/music/' || 
                       url.pathname === '/main/';

    if (isDocument) {
        event.respondWith(
            caches.match(event.request).then((cachedResponse) => {
                const networkFetch = fetch(event.request).then((networkResponse) => {
                    const responseClone = networkResponse.clone();
                    caches.open(CACHE_NAME).then((cache) => {
                        cache.put(event.request, responseClone);
                    });
                    return networkResponse;
                }).catch(() => cachedResponse); // Safe offline fallback

                return cachedResponse || networkFetch;
            })
        );
        return;
    }

    // Strategy C: Global Assets (SVGs, UI Images, CDN scripts) -> Cache First Fallback
    event.respondWith(
        caches.match(event.request).then((cachedResponse) => {
            return cachedResponse || fetch(event.request);
        })
    );
});

// ═══════════════════════════════════════════════════════════════
//  PORTAL BACKGROUND PREFETCH ENGINE
//  Listens for the payload sent from portal.html and loops through 
//  the target routes strictly one-by-one to protect thread performance.
// ═══════════════════════════════════════════════════════════════
self.addEventListener('message', (event) => {
    if (event.data && event.data.type === 'PREFETCH_ORDERED') {
        const urls = event.data.urls;

        event.waitUntil(
            (async () => {
                const cache = await caches.open(CACHE_NAME);

                // Runs sequentially down the precise array pipeline you passed
                for (const url of urls) {
                    try {
                        const response = await fetch(url);
                        if (response.ok) {
                            await cache.put(url, response.clone());
                            console.log(`[SW Engine] Successfully warmed cache for: ${url}`);
                        }
                    } catch (err) {
                        console.error(`[SW Engine] Skipping path download failure: ${url}`, err);
                    }
                }
                console.log('[SW Engine] Complete sequence caching successfully executed.');
            })()
        );
    }
});