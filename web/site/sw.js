// Сайт без интернета. Страница берётся из сети, а если её нет - из сохранённой копии.
const CACHE = 'lemma-0a381d94a711', FILES = ["./", "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png", "font1.woff2", "font2.woff2", "font3.woff2", "font4.woff2", "font5.woff2", "font6.woff2", "font7.woff2", "font8.woff2", "mt/bcbdc1781afb/engine.js", "mt/bcbdc1781afb/engine.wasm", "mt/bcbdc1781afb/engine.worker.js", "mt/bcbdc1781afb/run.js"];
// Заголовки для общей памяти на случай, если хостинг не учёл файл _headers.
const shared = r => {
  if (!r || !r.ok || r.redirected || r.type === 'opaque') return r;
  const h = new Headers(r.headers);
  h.set('Cross-Origin-Opener-Policy', 'same-origin'); h.set('Cross-Origin-Embedder-Policy', 'require-corp');
  return new Response(r.body, { status: r.status, headers: h });
};
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES))) });
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith('lemma-') && x !== CACHE).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  const get = e.request.mode === 'navigate' ? fetch(e.request).catch(() => caches.match('./'))
    : caches.match(e.request, { ignoreSearch: true }).then(r => r || fetch(e.request));
  e.respondWith(get.then(shared));
});
