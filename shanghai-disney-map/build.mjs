// 打包成一个独立的 index.html：npm install && npm run build
import { build } from 'esbuild';
import fs from 'node:fs';
import { staticHtml } from './src/static.js';
const r = await build({ entryPoints: ['src/main.js'], bundle: true, minify: true, format: 'iife', target: 'es2020', write: false, legalComments: 'none', loader: { '.json': 'json' } });
const js = r.outputFiles[0].text.replace(/<\/script/g, '<\\/script');
const json = f => JSON.parse(fs.readFileSync(f, 'utf8'));
fs.writeFileSync('index.html', fs.readFileSync('src/template.html', 'utf8').replace('<!--STATIC-->', () => staticHtml(json('src/park.json'), json('src/nav.json'))).replace('/*BUNDLE*/', () => js));
console.log(`index.html ${(fs.statSync('index.html').size / 1024).toFixed(0)} KB`);
