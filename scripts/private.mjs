// Private viewer. Keep content out of public/, dist/ and the competition package.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { link, mkdtemp, open, readFile, lstat, rmdir, unlink } from 'node:fs/promises';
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
let budget = 120_000_000;
for (const [name,sum] of Object.entries(index)) {
  if (!/^(?:result\.json|words\.json|clip\.webm|captions\.vtt|frame-\d+\.jpg)$/.test(name)) continue;
  const file = base + '/' + name;
  const info = await lstat(file);
  assert.ok(info.isFile() && info.size < 100_000_000 && info.size <= budget);
  budget -= info.size;
  const data = await readFile(file);
  assert.equal(data.length,info.size);
  assert.equal(sha(data),sum);
  payload[name] = data.toString('base64');
  checks[name] = sum;
}
if (process.argv[3] === '--reviewed') {
  const chunks = [];
  let length = 0;
  for await (const part of process.stdin) {
    length += part.length;
    assert.ok(length <= 16384);
    chunks.push(part);
  }
  const bytes = Buffer.concat(chunks);
  const view = JSON.parse(bytes.toString('utf8'));
  assert.equal(view.result_sha256,checks['result.json']);
  assert.equal(view.source_sha256,base.split('/').at(-1));
  checks['review.json'] = sha(bytes);
  payload['review.json'] = bytes.toString('base64');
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
assert.ok(Buffer.byteLength(html)<=180_000_000);
const stage = process.argv[4] ?? await mkdtemp('data/jobs/.viewer-');
assert.match(stage,/^data\/jobs\/\.viewer-[a-zA-Z0-9_-]+$/);
const info = await lstat(stage);
assert.ok(info.isDirectory() && info.uid===process.getuid() && !(info.mode & 0o077));
const part = stage + '/copy';
try {
  const writer=await open(part,'wx',0o600);
  try {
    try { await writer.writeFile(html); await writer.sync(); }
    finally { await writer.close(); }
    try { await link(part,path); }
    catch(e) {
      if (e.code !== 'EEXIST') throw e;
      const existing = await lstat(path);
      if (!existing.isFile() || existing.nlink !== 1 || (existing.mode & 0o077) || existing.uid !== process.getuid() ||
          existing.size !== Buffer.byteLength(html) || sha(await readFile(path))!==sha(html)) throw e;
    }
  } finally { await unlink(part); }
} finally {
  if (process.argv[4]===undefined) await rmdir(stage);
}
if (process.argv[3] === '--check') {
  execFileSync(process.execPath,['scripts/private-check.mjs',path],{stdio:'inherit',timeout:60000});
} else console.log('Local recording embedded · keep private · open in browser',path);
