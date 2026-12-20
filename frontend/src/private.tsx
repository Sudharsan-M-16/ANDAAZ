import { createRoot } from 'react-dom/client';
import { Player } from './App';
import { readPersonal } from './lesson';
import { readMarkers } from './lookup';
import { readReview } from './review';

type Payload = { [name: string]: string };

async function open(payload: Payload, checksum: string) {
  async function verify(name: string, sha: string) {
    const bytes = Uint8Array.from(atob(payload[name]), c => c.charCodeAt(0));
    const actual = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
      .map(value => value.toString(16).padStart(2, '0')).join('');
    if (actual !== sha) throw new Error('Damaged file');
    return bytes;
  }
  const manifest = JSON.parse(new TextDecoder().decode(await verify('index', checksum))) as Payload;
  const lesson = readPersonal(JSON.parse(new TextDecoder().decode(await verify('result.json', manifest['result.json']))));
  const review = Object.hasOwn(manifest, 'review.json') ?
    readReview(JSON.parse(new TextDecoder().decode(await verify('review.json', manifest['review.json']))),
      lesson, manifest['result.json']) : undefined;
  const markers = Object.hasOwn(manifest, 'words.json') ?
    await readMarkers(JSON.parse(new TextDecoder().decode(await verify('words.json', manifest['words.json']))), lesson) : [];
  const clip = await verify('clip.webm', lesson.video_sha256);
  const track = await verify('captions.vtt', manifest['captions.vtt']);
  const frames = lesson.moments.flatMap(m => m.candidates);
  const pictures = await Promise.all(frames.map(f => verify('frame-' + f.at_ms + '.jpg', f.sha256)));
  const video = URL.createObjectURL(new Blob([clip], { type: 'video/webm' }));
  const captions = URL.createObjectURL(new Blob([track], { type: 'text/vtt' }));
  const images = new Map(frames.map((f,i) => [f, URL.createObjectURL(new Blob([pictures[i]], { type: 'image/jpeg' }))]));
  return <Player lesson={lesson} video={video} captions={captions} markers={markers} review={review} image={f => images.get(f) ?? ''} />;
}

async function start() {
  const root = document.getElementById('root');
  if (!root) throw new Error('Missing private viewer');
  try {
    const payload = JSON.parse(document.getElementById('payload')?.textContent ?? '');
    const player = await open(payload, root.dataset.seal ?? '');
    createRoot(root).render(player);
  } catch {
    root.textContent = 'This copy could not be verified. Rebuild it with make local-viewer.';
    root.setAttribute('role', 'alert');
  }
}
void start();
