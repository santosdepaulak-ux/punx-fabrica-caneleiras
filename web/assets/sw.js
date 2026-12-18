/* Service worker: assets em cache; HTML/navegação sempre na rede (com fallback offline). */
const CACHE = "punx-v3";
const PRECACHE = [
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

  const api =
    url.pathname.startsWith("/auth/") ||
    url.pathname.startsWith("/calcular") ||
    url.pathname.startsWith("/producao/") ||
    url.pathname.startsWith("/estoque/") ||
    url.pathname.startsWith("/pdf") ||
    url.pathname.startsWith("/export/") ||
    url.pathname.startsWith("/cron/") ||
    url.pathname === "/tv" ||
    url.pathname === "/saude" ||
    url.pathname === "/sw.js";
  if (api) return;

  const navegacao =
    req.mode === "navigate" ||
    (req.headers.get("accept") || "").includes("text/html") ||
    url.pathname === "/" ||
    url.pathname === "/redefinir";

  if (navegacao) {
    event.respondWith(
      fetch(req)
        .then((res) => res)
        .catch(() =>
          caches.match("/").then((c) => c || new Response("Offline. Abra de novo quando tiver rede.", { status: 503 }))
        )
    );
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
      return fetched.then((res) => res || cached);
    })
  );
});
