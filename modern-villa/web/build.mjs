// 打包：
//   dist/            多文件版（index.html + app.js + villa.glb + villa_data.json），要用本地服务器或网页托管打开
//   dist/villa.html  单文件版，模型和数据都内嵌，双击就能开
// 如果 assets/soft.glb 存在，会一起带上。
import { build } from 'esbuild';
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
writeFileSync('dist/villa_data.json', JSON.stringify(data));
if (hasSoft) copyFileSync('assets/soft.glb', 'dist/soft.glb');
else if (existsSync('dist/soft.glb')) rmSync('dist/soft.glb');

const inline = {
  data,
  glb: readFileSync('assets/villa.glb').toString('base64'),
  soft: hasSoft ? readFileSync('assets/soft.glb').toString('base64') : null,
};
const safe = (s) => s.replace(/<\/script/gi, '<\\/script');
writeFileSync('dist/villa.html', tpl.replace('<!--APP-->', () =>
  `<script>window.__VILLA_INLINE__=${safe(JSON.stringify(inline))};</script>\n<script>${safe(js)}</script>`));
console.log('built', hasSoft ? '(with soft.glb)' : '(no soft.glb)');
