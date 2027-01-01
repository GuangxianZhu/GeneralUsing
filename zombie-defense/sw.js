// 离线缓存：先用缓存秒开，同时后台拉新版本，下次打开生效
const CACHE = 'zd-v27';
const FILES = [
  './', './index.html', './manifest.webmanifest', './icon-180.png', './icon-192.png', './icon-512.png', './css/game.css', './fonts/dy.woff2',
  './js/data.js', './js/engine.js', './js/meta.js', './js/rig.js', './js/sprites.js', './js/render.js', './js/audio.js', './js/changelog.js', './js/quiz.js', './js/ui.js',
  './quiz/bank_e.js', './quiz/bank_m.js', './quiz/bank_p.js', './quiz/gen.js', './quiz/fig.js',
  './assets/rigs.js',
];
// 贴图：按 assets/index.js 的清单一起缓存，路上没网也有画面
for (const [dir, key] of [['./assets/', 'ZD_ASSETS'], ['./assets/ui/', 'ZD_UI_ASSETS']]) {
  try {
    importScripts(dir + 'index.js');
    FILES.push(dir + 'index.js');
    const list = self[key] || {};
    for (const id in list) {
      const n = list[id];
      if (n < 0) for (let k = 1; k <= -n; k++) FILES.push(`${dir}${id}_${k}.webp`);
      else FILES.push(`${dir}${id}.webp`);
    }
  } catch (e) { /* 没有清单就跳过 */ }
}

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});

// 同一个网址下还有别的网页，只清自己的旧缓存
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('zd-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(caches.open(CACHE).then(async c => {
    const hit = await c.match(e.request, { ignoreSearch: true });
    const net = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; }).catch(() => hit);
    return hit || net;
  }));
});
