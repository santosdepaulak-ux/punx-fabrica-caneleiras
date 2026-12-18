/* Service worker mínimo: cache de casca estática para abrir offline o login. */
const CACHE = "punx-v1";
const PRECACHE = [
  "/",
  "/assets/manifest.webmanifest",
  "/assets/icon-192.png",
  "/assets/icon-512.png",
  "/assets/logo.jpg",
  "/assets/lucide.min.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // API e mutações: sempre rede
  if (
    url.pathname.startsWith("/auth/") ||
    url.pathname.startsWith("/calcular") ||
    url.pathname.startsWith("/producao/") ||
    url.pathname.startsWith("/estoque/") ||
    url.pathname.startsWith("/pdf") ||
    url.pathname.startsWith("/export/") ||
    url.pathname === "/tv"
  ) {
    return;
  }
  event.respondWith(
    caches.match(req).then((cached) => {
      const fetched = fetch(req)
        .then((res) => {
          if (res && res.ok && url.pathname.startsWith("/assets/")) {
            const clone = res.clone();
            caches.open(CACHE).then((cache) => cache.put(req, clone));
          }
          return res;
        })
        .catch(() => cached);
      return cached || fetched;
    })
  );
});
