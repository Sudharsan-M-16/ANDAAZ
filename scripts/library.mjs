// Compile only trusted reader code. No recordings, configuration or runtime data enter Vite.
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';

// Pin the bundled OFL font files and notices before Vite includes them.
const hashes = {
  'NotoSansTamil.ttf':'aa3a9b321f4b0bb2c40203ffbde9af89713227866e0e13f76e5b9eeea727cf88',
  'NotoSansDevanagari.ttf':'14ec4af41f27482216d1c2229f417ff9b1425e1babb014e57d1d40d03229853e',
  'NotoSansTamil-OFL.txt':'68d71f0905104e5831d1fb427aee96c210cd39a3d6ac1cff30e6d8bcf41f5d18',
  'NotoSansDevanagari-OFL.txt':'2fc8248c8a907cb845b1317c824b975109e4e4a89bc917810575c1fd1d11861f',
};
for (const [name,want] of Object.entries(hashes)) {
  const data=await readFile(resolve('frontend/src/books/fonts',name));
  if (createHash('sha256').update(data).digest('hex')!==want) throw Error('Invalid reader asset');
}
import { build } from '../frontend/node_modules/vite/dist/node/index.js';

const entry=process.argv[2]==='cards'?'CardReader.tsx':'reader.tsx';
const result = await build({
  root:resolve('frontend'), configFile:false, envFile:false, publicDir:false, logLevel:'silent',
  esbuild:{jsx:'automatic'}, define:{'process.env.NODE_ENV':JSON.stringify('production')},
  build:{write:false,cssCodeSplit:false,minify:'esbuild',target:'es2022',
    lib:{entry:resolve('frontend/src/books',entry), name:'Library',formats:['iife']}}
});
const files = [result].flatMap(b=>b).flatMap(b=>b.output);
const code = files.find(f=>f.type==='chunk')?.code;
const css = files.find(f=>f.type==='asset' && f.fileName.endsWith('.css'))?.source;
if (!code || typeof css!=='string' || !css || /<\/script/i.test(code) || /<\/style/i.test(css)) {
  throw new Error('Invalid standalone reader');
}
process.stdout.write(JSON.stringify({code,css}));
