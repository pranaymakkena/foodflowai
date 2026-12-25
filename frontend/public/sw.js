/*
 * FoodFlow AI service worker: lets Kitchen mode open without internet.
 *  - Pages: network first, so a new release shows as soon as it is online; the last copy is used offline.
 *  - App files under /static/ (their names change with each release): cache first.
 *  - Dish photos (/menu/photos/..., never change): cache first.
 * API data is not cached here; the app keeps its own copy of the last answer (src/utils/offline.js).
 */
const VERSION = 'foodflow-v1';
const SHELL = ['/', '/index.html', '/foodflow-logo.png', '/site.webmanifest'];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const putInCache = (req, res) => {
  if (res && (res.ok || res.type === 'opaque')) {
    const copy = res.clone();
    caches.open(VERSION).then((c) => c.put(req, copy));
  }
  return res;
};

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  if (url.pathname.startsWith('/menu/photos/')) {
    event.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => putInCache(req, res))));
    return;
  }
  if (url.origin !== self.location.origin) return;

  if (req.mode === 'navigate') {
    event.respondWith(fetch(req)
      .then((res) => { putInCache('/index.html', res.clone()); return res; })
      .catch(() => caches.match('/index.html')));
    return;
  }
  if (url.pathname.startsWith('/static/') || SHELL.includes(url.pathname) || /\.(png|svg|ico|woff2?)$/.test(url.pathname)) {
    event.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => putInCache(req, res))));
  }
});
