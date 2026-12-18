// Local viewer for the built lesson. No packages, write API, or network dependencies.
import { createServer } from 'node:http';
import { createReadStream, lstatSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = dirname(fileURLToPath(import.meta.url));
const port = 5174;
const types = {
  html: 'text/html', css: 'text/css', js: 'text/javascript', json: 'application/json',
  jpg: 'image/jpeg', webm: 'video/webm', vtt: 'text/vtt', txt: 'text/plain',
};
const asset = /^\/(index\.html|assets\/[-\w]+\.(css|js)|(?:lesson|held-out)\/(clip\.webm|captions\.vtt|CREDITS\.txt|result\.json|frame-\d+\.jpg))$/;

function checked(path) {
  let location = root;
  for (const part of ['frontend', 'dist', ...path.split('/')]) {
    location = join(location, part);
    if (lstatSync(location).isSymbolicLink()) throw new Error('Refusing links');
  }
  if (!lstatSync(location).isFile()) throw new Error('Missing file');
  return location;
}

checked('index.html');
const server = createServer((req, res) => {
  const end = status => res.writeHead(status).end();
  if (!['127.0.0.1:' + port, 'localhost:' + port].includes(req.headers.host)) return end(403);
  if (!['GET', 'HEAD'].includes(req.method)) return end(405);
  const url = req.url === '/' ? '/index.html' : req.url;
  if (!asset.test(url)) return end(404);
  let path;
  try { path = checked(url.slice(1)); } catch { return end(404); }
  const size = lstatSync(path).size;
  let first = 0, last = size - 1;
  const range = req.headers.range;
  if (range !== undefined) {
    const match = /^bytes=(\d+)-(\d*)$/.exec(range);
    if (!match) return end(416);
    first = Number(match[1]);
    if (match[2]) last = Math.min(last, Number(match[2]));
    if (first > last) return end(416);
    res.setHeader('Content-Range', `bytes ${first}-${last}/${size}`);
  }
  res.writeHead(range ? 206 : 200, {
    'Content-Type': types[url.split('.').at(-1)], 'Content-Length': last - first + 1,
    'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer', 'Cross-Origin-Resource-Policy': 'same-origin',
    'Content-Security-Policy': "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
  });
  if (req.method === 'HEAD') return res.end();
  const stream = createReadStream(path, { start: first, end: last });
  stream.on('error', () => res.destroy());
  res.on('close', () => stream.destroy());
  stream.pipe(res);
});
server.listen(port, '127.0.0.1', () => {
  console.log('ANDAAZ local playback at http://127.0.0.1:' + port + '/   Ctrl+C to stop');
});
if (process.argv.includes('--probe')) setTimeout(() => server.close(), 35000).unref();
