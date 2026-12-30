// 打开过的页面断网也能再打开。页面内容变了，版本号跟着变，旧缓存自动清掉
const C = 'offline-notes-0642802a7b';
self.addEventListener('install', e => e.waitUntil(caches.open(C).then(c => c.add('./')).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys()
  .then(k => Promise.all(k.filter(n => n.startsWith('offline-notes-') && n !== C).map(n => caches.delete(n))))
  .then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || !/(\/|\.html)$/.test(u.pathname)) return;
  const key = u.pathname.endsWith('/index.html') ? './' : u.pathname;
  e.respondWith(caches.open(C).then(async c => await c.match(key) || fetch(e.request).then(r => {
    if (r.ok) e.waitUntil(c.put(key, r.clone()));
    return r;
  })));
});
