#!/usr/bin/env node
// 把 md/ 里的报告打成一篇一个文件的离线网页，再生成目录页、sw.js 和 zip。
//   node tools/build.mjs          生成
//   node tools/build.mjs --check  只检查是否最新，返回 0 才算最新
// 不用装包。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { Marked } from './vendor/marked.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.dirname(HERE);
const MD = path.join(OUT, 'md');
const MERMAID = path.join(HERE, 'mermaid');
const ZIP = '全部离线报告.zip';
const CHECK = process.argv.includes('--check');

const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const read = (f) => fs.readFileSync(f, 'utf8').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
const stop = (s) => { console.error('✗ ' + s); process.exit(1); };
const isUrl = (h) => /^[a-z][a-z\d+.-]*:|^\/\//i.test(h);

// ---- 1. 目录登记和 md/ 要一一对应 ----
const groups = JSON.parse(read(path.join(HERE, 'catalog.json')));
const items = groups.flatMap((g) => g.items);
items.forEach((it, i) => { it.num = String(i + 1).padStart(2, '0'); it.file = `${it.num}-${it.name}.html`; });
const byMd = new Map(items.map((it) => [it.md, it]));
if (byMd.size !== items.length) stop('catalog.json 里有重复登记');
const onDisk = fs.readdirSync(MD).filter((f) => f.endsWith('.md'));
for (const f of onDisk) if (!byMd.has(f)) stop(`md/${f} 还没登记到 tools/catalog.json`);
for (const f of byMd.keys()) if (!onDisk.includes(f)) stop(`catalog.json 里的 ${f} 在 md/ 找不到`);

// ---- 2. 公开前检查：密钥、本机路径、邮箱 ----
const BAD = [
  ['密钥', /sk-ant-[a-z0-9]+-[\w-]{20,}|sk-(?:proj-)?[A-Za-z0-9]{40,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}|AIza[\w-]{35}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----/],
  ['本机路径', /\/home\/[\w-]+\/|\/Users\/[\w-]+\/|[A-Z]:\\[\w\u4e00-\u9fff]|file:\/\//],
  ['邮箱', /[\w.+-]+@[\w-]+\.[a-z]{2,}/i],
];

// ---- 3. Markdown → HTML ----
const MIME = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp' };
const dataUri = (f) => `data:${MIME[path.extname(f).toLowerCase()]};base64,${fs.readFileSync(f).toString('base64')}`;
const usedImages = new Set();
const usedMermaid = new Set();

function render(it) {
  const src = read(path.join(MD, it.md));
  for (const [what, re] of BAD) { const m = re.exec(src); if (m) stop(`md/${it.md} 里疑似有${what}：${m[0].slice(0, 12)}…`); }
  it.title = (src.match(/^#\s+(.+)$/m)?.[1] || it.name).replace(/[*`]/g, '').trim();
  it.images = 0;
  const md = new Marked({ gfm: true });
  // 标准规则下「按**「某某」**处理」这种紧挨中文标点的加粗会失效，这里放宽
  md.use({ extensions: [{ name: 'cjkStrong', level: 'inline', start: (s) => s.indexOf('**'),
    tokenizer(s) {
      const m = /^\*\*(?![\s*])((?:`[^`]*`|(?!\*\*)[^\n])*?[^\s*])\*\*(?!\*)/.exec(s);
      if (m) return { type: 'cjkStrong', raw: m[0], tokens: this.lexer.inlineTokens(m[1]) };
    },
    renderer(t) { return `<strong>${this.parser.parseInline(t.tokens)}</strong>`; } }] });
  md.use({ renderer: {
    image({ href, text }) {
      if (isUrl(href)) stop(`${it.md} 用了网上的图片，断网看不到：${href}`);
      const p = path.resolve(MD, decodeURIComponent(href));
      if (!fs.existsSync(p) || !MIME[path.extname(p).toLowerCase()]) stop(`${it.md} 的图片找不到：${href}`);
      usedImages.add(path.relative(MD, p).split(path.sep).join('/'));
      it.images++;
      return `<img alt="${esc(text)}" src="${dataUri(p)}">`;
    },
    code({ text, lang }) {
      if (lang === 'mermaid') {
        const name = sha(text.trim()).slice(0, 16) + '.png', p = path.join(MERMAID, name);
        if (!fs.existsSync(p)) stop(`${it.md} 有流程图还没画成图片，请存成 tools/mermaid/${name}：\n${text}`);
        usedMermaid.add(name);
        it.images++;
        const w = fs.readFileSync(p).readUInt32BE(16) / 2;
        return `<div class="flow"><img alt="流程图" style="width:${Math.round(w)}px;min-width:${Math.round(w * 0.75)}px" src="${dataUri(p)}"></div>\n`;
      }
      // 按最宽一行算字号，让示意图尽量在手机上一屏放下，最小 9px
      const width = Math.max(1, ...text.split('\n').map((l) => [...l].reduce((n, c) => n + (c.codePointAt(0) >= 0x2e80 ? 1 : 0.61), 0)));
      return `<pre><code style="font-size:clamp(9px,calc((100vw - 64px)/${width.toFixed(1)}),13px)">${esc(text)}</code></pre>\n`;
    },
    link({ href, tokens }) {
      const text = this.parser.parseInline(tokens);
      if (href.startsWith('#')) return text;
      if (isUrl(href)) return `<a href="${esc(href)}" target="_blank" rel="noopener">${text}</a>`;
      const to = byMd.get(path.posix.normalize(decodeURIComponent(href.split('#')[0])));
      if (!to) stop(`${it.md} 的链接指向没公开的文件：${href}`);
      return `<a href="${esc(encodeURI(to.file))}">${text}</a>`;
    },
  } });
  const body = md.parse(src).replace(/<table>/g, '<div class="tb"><table>').replace(/<\/table>/g, '</table></div>');
  const chars = (src.replace(/```mermaid[\s\S]*?```|\]\([^)]*\)/g, '').match(/[\u3040-\u9fff]/g) || []).length;
  it.minutes = Math.max(1, Math.round(chars / 400));
  const fill = { TITLE: esc(it.title), BODY: body };
  return Buffer.from(read(path.join(HERE, 'page.html')).replace(/\{\{(\w+)\}\}/g, (_, k) => fill[k]));
}

// ---- 4. zip：时间固定，内容没变时压缩包也不变。标成 Unix 格式，否则有的解压工具会把中文文件名解成乱码 ----
function zip(files) {
  const day = ((2026 - 1980) << 9) | (1 << 5) | 1, locals = [], centrals = [];
  let offset = 0;
  for (const [name, data] of files) {
    const fn = Buffer.from(name), small = zlib.deflateRawSync(data, { level: 9 }), head = Buffer.alloc(26);
    head.writeUInt16LE(20, 0); head.writeUInt16LE(0x800, 2); head.writeUInt16LE(8, 4); head.writeUInt16LE(day, 8);
    head.writeUInt32LE(zlib.crc32(data), 10); head.writeUInt32LE(small.length, 14); head.writeUInt32LE(data.length, 18); head.writeUInt16LE(fn.length, 22);
    const local = Buffer.concat([Buffer.from('PK\x03\x04', 'latin1'), head, fn, small]), tail = Buffer.alloc(14);
    tail.writeUInt32LE((0o100644 << 16) >>> 0, 6); tail.writeUInt32LE(offset, 10);
    centrals.push(Buffer.concat([Buffer.from('PK\x01\x02\x14\x03', 'latin1'), head, tail, fn]));
    locals.push(local);
    offset += local.length;
  }
  const central = Buffer.concat(centrals), end = Buffer.alloc(22);
  end.write('PK\x05\x06', 'latin1');
  end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10); end.writeUInt32LE(central.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, central, end]);
}

// ---- 5. 组装 ----
const made = new Map(items.map((it) => [it.file, render(it)]));
const mb = (n) => Math.max(n / 1e6, 0.1).toFixed(1);
const rows = (online) => groups.map((g) => `<h2>${esc(g.group)}</h2>\n` + g.items.map((it) => {
  const [, m, d] = it.date.split('-').map(Number), f = esc(it.file);
  return `<div class="r"><a class="t" href="${f}"><b>${it.num}</b><span>${esc(it.title)}<small>${m} 月 ${d} 日，约 ${it.minutes} 分钟${it.images ? `，${it.images} 张图` : ''}，${mb(made.get(it.file).length)} MB</small></span></a>`
    + (online ? `<a class="d" href="${f}" download="${f}">下载</a>` : '') + '</div>';
}).join('\n')).join('\n');
const catalog = read(path.join(HERE, 'catalog.html'));
const fillCatalog = (t, v) => t.replace(/__([A-Z]+)__/g, (_, k) => v[k]);

const offlineIndex = Buffer.from(fillCatalog(catalog.replace(/<!--online-->[\s\S]*?<!--\/online-->\n?/g, '').replace('，点「下载」存成文件', ''),
  { COUNT: items.length, ROWS: rows(false) }));
const zipped = zip([
  ['离线报告/index.html', offlineIndex],
  ...[...made].map(([f, b]) => ['离线报告/' + f, b]),
  ...items.map((it) => ['离线报告/md/' + it.md, fs.readFileSync(path.join(MD, it.md))]),
  ...[...usedImages].sort().map((f) => ['离线报告/md/' + f, fs.readFileSync(path.join(MD, f))]),
]);
const index = fillCatalog(catalog.replace(/<!--\/?online-->/g, ''),
  { COUNT: items.length, ROWS: rows(true), ZIP, ZIPMB: (zipped.length / 1e6).toFixed(1) });
const vers = Object.fromEntries([...made].map(([f, b]) => [f, sha(b).slice(0, 10)]));   // 每篇一个版本号，手机上只重存改过的
made.set('index.html', Buffer.from(index));
made.set('sw.js', Buffer.from(read(path.join(HERE, 'sw.js')).replace('__FILES__', () => JSON.stringify(vers, null, 1))));
made.set(ZIP, zipped);

const extra = fs.readdirSync(OUT).filter((f) => /^\d\d-.+\.html$/.test(f) && !made.has(f));
const images = fs.readdirSync(path.join(MD, 'images'), { recursive: true, withFileTypes: true }).filter((d) => d.isFile())
  .map((d) => path.relative(MD, path.join(d.parentPath, d.name)).split(path.sep).join('/'));
for (const f of images) if (!usedImages.has(f)) stop(`md/${f} 没有报告在用，请删掉`);
for (const f of fs.readdirSync(MERMAID)) if (!usedMermaid.has(f)) stop(`tools/mermaid/${f} 没有报告在用，请删掉`);
if (CHECK) {
  const stale = [...made].filter(([f, b]) => !fs.existsSync(path.join(OUT, f)) || !fs.readFileSync(path.join(OUT, f)).equals(b)).map(([f]) => f);
  if (stale.length || extra.length) stop(`不是最新：${[...stale, ...extra].join('、')}。运行 node tools/build.mjs`);
  console.log(`✓ 已是最新，共 ${items.length} 篇`);
} else {
  for (const f of extra) fs.rmSync(path.join(OUT, f));   // 改名或删掉的报告，旧网页一起清掉
  for (const [f, b] of made) fs.writeFileSync(path.join(OUT, f), b);
  console.log(`✓ ${items.length} 篇，zip ${(zipped.length / 1e6).toFixed(1)} MB`);
}
