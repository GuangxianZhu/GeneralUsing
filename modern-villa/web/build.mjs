// 打包：
//   dist/            多文件版（index.html + app.js + villa.glb + villa_data.json），要用本地服务器或网页托管打开
//   dist/villa.html  单文件版，模型和数据都内嵌，双击就能开
// 如果 assets/soft.glb 存在，会一起带上。
import { build } from 'esbuild';
import { gzipSync } from 'node:zlib';
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, existsSync, rmSync } from 'node:fs';

mkdirSync('dist', { recursive: true });
await build({
  entryPoints: ['src/main.js'], bundle: true, minify: true, format: 'iife', target: 'es2020',
  outfile: 'dist/app.js', legalComments: 'none',
});
const tpl = readFileSync('index.template.html', 'utf8');
const js = readFileSync('dist/app.js', 'utf8');
const hasSoft = existsSync('assets/soft.glb');

writeFileSync('dist/index.html', tpl.replace('<!--APP-->', '<script src="app.js"></script>'));
copyFileSync('assets/villa.glb', 'dist/villa.glb');
const data = JSON.parse(readFileSync('assets/villa_data.json', 'utf8'));
data.has_soft = hasSoft;
const hasEstate = existsSync('assets/estate.glb');
data.has_estate = hasEstate;
if (hasEstate) copyFileSync('assets/estate.glb', 'dist/estate.glb');
writeFileSync('dist/villa_data.json', JSON.stringify(data));
if (hasSoft) copyFileSync('assets/soft.glb', 'dist/soft.glb');
else if (existsSync('dist/soft.glb')) rmSync('dist/soft.glb');

const zip = (buf) => gzipSync(buf, { level: 9 }).toString('base64');
const inline = {
  data: zip(Buffer.from(JSON.stringify(data))),
  glb: zip(readFileSync('assets/villa.glb')),
  soft: hasSoft ? zip(readFileSync('assets/soft.glb')) : null,
  estate: hasEstate ? zip(readFileSync('assets/estate.glb')) : null,
};
const safe = (s) => s.replace(/<\/script/gi, '<\\/script');
writeFileSync('dist/villa.html', tpl.replace('<!--APP-->', () =>
  `<script>window.__VILLA_INLINE__=${safe(JSON.stringify(inline))};</script>\n<script>${safe(js)}</script>`));
console.log('built', hasSoft ? '(with soft.glb)' : '(no soft.glb)');
