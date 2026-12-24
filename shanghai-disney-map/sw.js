// 联网时取最新版，断网或 4 秒没响应就用上次的缓存
const C = 'shdr-map-v1';
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.add('./')).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || e.request.mode !== 'navigate') return;
  const net = fetch(e.request).then(async r => { if (r.ok) { const c = await caches.open(C); await c.put('./', r.clone()); } return r; });
  e.waitUntil(net.catch(() => {}));
  const slow = new Promise(r => setTimeout(r, 4000)).then(() => caches.match('./'));
  e.respondWith(Promise.race([net, slow.then(r => r || net)]).catch(async () => (await caches.match('./')) || Response.error()));
});
