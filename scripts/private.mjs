// Private viewer. Keep content out of public/, dist/ and the competition package.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFile, lstat, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { build } from '../frontend/node_modules/vite/dist/node/index.js';

const base = process.argv[2];
assert.match(base, /^data\/jobs\/private\/[0-9a-f]{64}$/);
assert.ok((await lstat(base)).isDirectory());
const built = await build({
  root: resolve('frontend'), configFile: false, envFile:false, publicDir:false, logLevel:'error',
  esbuild: { jsx:'automatic' },
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: {
    write:false, cssCodeSplit:false, minify:'esbuild', target:'es2022',
    lib:{ entry:resolve('frontend/src/private.tsx'), name:'PrivateViewer', formats:['iife'] },
  }
});
const files = [built].flat().flatMap(r=>r.output);
const js = files.find(f=>f.type==='chunk')?.code;
const css = files.find(f=>f.type==='asset' && f.fileName.endsWith('.css'))?.source;
assert.ok(js && typeof css==='string' && css.length > 0);
assert.doesNotMatch(js, /<\/script/i);
assert.doesNotMatch(css, /<\/style/i);
const sha = (data, encoding='hex') => createHash('sha256').update(data).digest(encoding);
const index = JSON.parse(await readFile(base + '/integrity.json','utf8'));
const payload = {}, checks = {};
for (const [name,sum] of Object.entries(index)) {
  if (!/^(?:result\.json|clip\.webm|captions\.vtt|frame-\d+\.jpg)$/.test(name)) continue;
  const file = base + '/' + name;
  const info = await lstat(file);
  assert.ok(info.isFile() && info.size < 100_000_000);
  const data = await readFile(file);
  assert.equal(sha(data),sum);
  payload[name] = data.toString('base64');
  checks[name] = sum;
}
const manifest = JSON.stringify(checks);
payload.index = Buffer.from(manifest).toString('base64');
const policy = "default-src 'none'; script-src 'sha256-" + sha(js,'base64') +
  "'; style-src 'sha256-" + sha(css,'base64') + "'; img-src blob:; media-src blob:; base-uri 'none'; form-action 'none'";
const html = '<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="' +
  policy + '"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ANDAAZ · Private lesson</title>' +
  '<style>' + css + '</style><body><div id="root" data-seal="' + sha(manifest) + '">Verifying private recording…</div>' +
  '<script id="payload" type="application/json">' + JSON.stringify(payload) + '</script><script>' + js + '</script></body></html>';
const path = 'data/jobs/lesson-' + sha(html).slice(0,16) + '.html';
try { await writeFile(path, html, { flag:'wx',mode:0o600 }); }
catch(e) {
  if (e.code !== 'EEXIST' || !(await lstat(path)).isFile() || sha(await readFile(path))!==sha(html)) throw e;
}
if (process.argv[3] === '--check') {
  execFileSync(process.execPath,['scripts/private-check.mjs',path],{stdio:'inherit',timeout:60000});
} else console.log('Local recording embedded · keep private · open in browser',path);
