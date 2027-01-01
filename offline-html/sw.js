// 旧版 offline-html 已迁至 HTML-classroom，仅用于清理本目录旧缓存并注销旧 Service Worker
// 只清理 offline-html 和 offline-html-*，不动同域名下的 classroom-offline、offline-notes 等其他缓存
const TARGET = 'https://guangxianzhu.github.io/HTML-classroom/offline-html/';

self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', e => e.waitUntil((async () => {
  try {
    const keys = await caches.keys();
    await Promise.all(
      keys
        .filter(k => k === 'offline-html' || k.startsWith('offline-html-'))
        .map(k => caches.delete(k))
    );
  } catch {}
  try {
    await self.registration.unregister();
  } catch {}
  try {
    const list = await self.clients.matchAll({ type: 'window' });
    for (const c of list) {
      if ('navigate' in c) c.navigate(TARGET).catch(() => {});
    }
  } catch {}
})()));
