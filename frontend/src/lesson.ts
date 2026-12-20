import development from '../../data/sources/mugu-bondibai.json' with { type: 'json' };
import evaluation from '../../data/sources/jollof.json' with { type: 'json' };
import checksums from '../../data/playback.json' with { type: 'json' };
import observations from '../../data/visual-observations.json' with { type: 'json' };
import patterns from '../../data/measure-patterns.json' with { type: 'json' };

export type Line = { start_ms: number; end_ms: number; text: string };
export type Frame = { frame_id: string; at_ms: number; source_sha256: string; sha256: string };
type Amount = { kind: 'stated'; quote: string } | { kind: 'unknown' };
type Alignment = { kind: 'visual'; frame_id: string; observation: string }
  | { kind: 'abstain' | 'unavailable'; reason: string };

export type Moment = {
  utterance_index: number;
  cue: keyof typeof headings;
  candidates: Frame[];
  alignment: Alignment;
  amounts: Amount[];
};

export type Lesson = {
  schema_version: 1;
  source: typeof development;
  video_sha256: string;
  transcript: {
    source_sha256: string;
    provenance: { kind: 'asr'; engine: string; version: string };
    utterances: Line[];
  };
  provider: { route: string; model: string; digest: string };
  moments: Moment[];
};

export type PersonalLesson = Omit<Lesson, 'source'> & {
  source: {
    role: 'private'; description: 'Private recording'; dish: string;
    credit: string; sha256: string; start_ms: 0; end_ms: number;
  }
};

const headings = {
  fry: 'Fry', hydrate: 'Add water', soften: 'Boil until soft', stir: 'Stir in',
  mix: 'Mix', thicken: 'Watch for thickening', season: 'Add the spices',
  pour: 'Pour', set: 'Cool and set', action: 'Cooking cue',
};

export function heading(moment: Moment, text: string) {
  if (moment.cue === 'action' || (moment.cue === 'fry' && !/^.*\bfry the \w+/i.test(text))) {
    const part = text.split(/[.!?]|\s+and\s+(stir|saut[eé]|mix)\b/i)[0].trim();
    return part.length <= 52 ? part : part.slice(0, 48).trimEnd() + '…';
  }
  const phrase = text.match(/\b(fry the \w+|stir in the \w+)\b/i)?.[0];
  if (phrase && phrase.toLowerCase().startsWith(moment.cue)) {
    return phrase[0].toUpperCase() + phrase.slice(1);
  }
  const first = moment.amounts[0];
  if (moment.cue === 'mix' && first.kind === 'stated' && text.toLowerCase().startsWith('mix for ' + first.quote)) {
    return 'Mix for ' + first.quote;
  }
  if (moment.cue === 'hydrate' && /\blentils\b/i.test(text)) return 'Add lentils and water';
  return headings[moment.cue];
}

export function clock(ms: number, exact = false) {
  const seconds = Math.floor(ms / 1000);
  const time = Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
  return exact ? time + '.' + String(ms % 1000).padStart(3, '0') : time;
}

export function selectedFrame(moment: Moment) {
  const answer = moment.alignment;
  return answer.kind === 'visual'
    ? moment.candidates.find(frame => frame.frame_id === answer.frame_id) : undefined;
}

// Input has already passed readLesson and byte verification. This is a
// chronological comparison, never an inference about an intermediate state.
export function earlierFrame(moment: Moment) {
  const target = selectedFrame(moment);
  if (!target) return;
  const index = moment.candidates.indexOf(target);
  const previous = moment.candidates[index - 1];
  if (previous && previous.at_ms < target.at_ms && previous.sha256 !== target.sha256 &&
      previous.source_sha256 === target.source_sha256) return previous;
}

export function inspectionPairs(moment: Moment) {
  const source = moment.candidates[0]?.source_sha256;
  return moment.candidates.flatMap((a, i) => moment.candidates.slice(i + 1)
    .filter(b => a.at_ms < b.at_ms && a.sha256 !== b.sha256 &&
      a.source_sha256 === source && b.source_sha256 === source)
    .map(b => [a, b] as const));
}

export type Folder = keyof typeof checksums;
export function folderOf(lesson: Lesson): Folder {
  return lesson.source.role === 'evaluation' ? 'held-out' : 'lesson';
}
export type Playback<T = Lesson> = { lesson: T; video: string; captions?: string; image: (frame: Frame) => string };

export function leadIn(moment: Moment, line: Line, start: number) {
  return Math.max(start, (selectedFrame(moment)?.at_ms ?? line.start_ms) - 2000);
}

export function amountUnknown(moment: Moment) {
  return moment.amounts.every(a => a.kind === 'unknown' || /\b(minutes?|seconds?|hours?|degrees?)\b/i.test(a.quote));
}

function integrity(digest: string) {
  const bytes = Array.from({ length: 32 }, (_, i) => parseInt(digest.slice(2 * i, 2 * i + 2), 16));
  return 'sha256-' + btoa(String.fromCharCode(...bytes));
}

export class MissingLesson extends Error {}

export async function openLesson(folder: Folder, signal: AbortSignal) {
  const response = await fetch('./' + folder + '/result.json', { signal, cache: 'no-store', redirect: 'error' });
  if (response.status === 404 || response.headers.get('Content-Type')?.includes('text/html')) throw new MissingLesson();
  check(response.ok);
  const bytes = await response.arrayBuffer();
  check(bytes.byteLength < 1000000);
  const hash = await crypto.subtle.digest('SHA-256', bytes);
  check('sha256-' + btoa(String.fromCharCode(...new Uint8Array(hash))) === integrity(checksums[folder]['result.json']));
  const lesson = readLesson(JSON.parse(new TextDecoder().decode(bytes)));
  check(folderOf(lesson) === folder);
  return verifyMedia(lesson, signal);
}

// Use the exact bytes checked by Fetch. A stale or partially copied lesson must
// never pair a valid observation with the wrong photograph or recording.
export async function verifyMedia(lesson: Lesson, signal: AbortSignal): Promise<Playback> {
  const folder = folderOf(lesson);
  async function checked(path: string, digest: string) {
    const response = await fetch('./' + folder + '/' + path, {
      integrity: integrity(digest),
      cache: 'no-store', redirect: 'error', signal,
    });
    check(response.ok);
    return response.blob();
  }
  const frames = lesson.moments.flatMap(moment => moment.candidates);
  const [clip, track, ...stills] = await Promise.all([
    checked('clip.webm', lesson.video_sha256),
    checked('captions.vtt', checksums[folder]['captions.vtt']),
    ...frames.map(frame => checked('frame-' + frame.at_ms + '.jpg', frame.sha256)),
  ]);
  signal.throwIfAborted();
  const video = URL.createObjectURL(clip);
  const captions = URL.createObjectURL(track);
  const images = new Map(frames.map((frame, i) => [frame, URL.createObjectURL(stills[i])]));
  signal.addEventListener('abort', () => {
    URL.revokeObjectURL(video);
    URL.revokeObjectURL(captions);
    images.forEach(url => URL.revokeObjectURL(url));
  }, { once: true });
  function image(frame: Frame) {
    const url = images.get(frame);
    if (!url) throw new Error('Missing verified frame');
    return url;
  }
  return { lesson, video, captions, image };
}

function check(condition: boolean) {
  if (!condition) throw new Error('The exported evidence does not match this recording.');
}

function isDigest(value: unknown) {
  return typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);
}

// The exported English patterns and observation vocabulary are parity-tested
// against the Python domain. A substring alone can drop "about" or a fraction.
const measure = new RegExp(patterns.measure, 'gi');
const ambiguousPrefix = new RegExp(patterns.ambiguousPrefix, 'i');
const ambiguousSuffix = new RegExp(patterns.ambiguousSuffix, 'i');

function supportedAmounts(amounts: Amount[], text: string) {
  if (!Array.isArray(amounts) || !amounts.length || amounts.length > 10) return false;
  const quotes = Array.from(text.matchAll(measure))
    .filter(m => !ambiguousPrefix.test(text.slice(0, m.index))
      && !ambiguousSuffix.test(text.slice(m.index + m[0].length)))
    .map(m => m[0]);
  if (!quotes.length) return amounts.length === 1 && amounts[0].kind === 'unknown';
  return amounts.length === quotes.length && amounts.every(
    (amount, i) => amount.kind === 'stated' && amount.quote === quotes[i],
  );
}

// The Python exporter owns the full schema. Refuse stale links and unsafe display
// values here too. Use only catalog URLs and numeric, in-clip frame paths.
export function readLesson(input: unknown): Lesson {
  const lesson = input as Lesson;
  const { transcript } = lesson;
  const source = lesson.source.role === 'evaluation' ? evaluation : development;
  check(lesson.source.role === source.role
    && lesson.source.sha256 === source.sha256 && lesson.source.license.url === source.license.url
    && lesson.source.original_url === source.original_url && lesson.source.title === source.title
    && lesson.source.commons_url === source.commons_url && lesson.source.license.evidence_url === source.license.evidence_url
    && lesson.source.start_ms === source.start_ms && lesson.source.end_ms === source.end_ms
    && lesson.source.license.id === source.license.id && lesson.source.license.status === 'verified'
    && lesson.source.creator === source.creator && transcript.source_sha256 === source.sha256);
  validateContent(lesson);
  return { ...lesson, source };
}

export function readPersonal(input: unknown): PersonalLesson {
  const lesson = input as PersonalLesson;
  const { source } = lesson;
  check(source.role === 'private' && source.description === 'Private recording'
    && source.start_ms === 0 && Number.isInteger(source.end_ms)
    && source.end_ms >= 30000 && source.end_ms <= 180000
    && isDigest(source.sha256) && [source.credit, source.dish].every(value =>
      typeof value === 'string' && value.length <= 400 && value.trim().length > 0));
  validateContent(lesson);
  return lesson;
}

function validateContent(lesson: Lesson | PersonalLesson) {
  const { transcript, moments, provider, source } = lesson;
  check(lesson.schema_version === 1 && isDigest(lesson.video_sha256)
    && transcript.source_sha256 === source.sha256
    && transcript.provenance.kind === 'asr' && transcript.provenance.engine === 'faster-whisper'
    && provider.model === 'qwen3-vl:4b-instruct' && provider.route === 'strands-agents 1.70.0 / Ollama'
    && provider.digest === '84f7ed8042fa7cdbd902f7dcb7d0370e032095047cc3244179f263b77b5bc318');
  const lines = transcript.utterances;
  check(Array.isArray(lines) && lines.length > 0 && lines.length <= 200);
  let end = source.start_ms;
  for (const line of lines) {
    check(Number.isInteger(line.start_ms) && Number.isInteger(line.end_ms)
      && end <= line.start_ms && line.start_ms < line.end_ms && line.end_ms <= source.end_ms
      && typeof line.text === 'string' && !!line.text.trim() && line.text.length <= 500);
    end = line.end_ms;
  }
  check(Array.isArray(moments) && (moments.length > 0 || source.role === 'private') && moments.length <= 9);
  let previous = -1;
  for (const moment of moments) {
    const index = moment.utterance_index;
    check(Number.isInteger(index) && index > previous && index < lines.length
      && Object.hasOwn(headings, moment.cue));
    previous = index;
    const line = lines[index];
    check(supportedAmounts(moment.amounts, line.text));
    check(Array.isArray(moment.candidates) && moment.candidates.length === 3);
    moment.candidates.forEach((frame, i) => {
      // Match sample_times() on the 24 fps clip, including the excerpt offset.
      const offset = line.start_ms - source.start_ms + Math.floor((line.end_ms - line.start_ms) * [2, 4, 5][i] / 6);
      check(frame.frame_id === 'ABC'[i] && frame.at_ms === source.start_ms + Math.floor(offset / 125) * 125
        && line.start_ms <= frame.at_ms && frame.at_ms < line.end_ms
        && frame.source_sha256 === source.sha256 && isDigest(frame.sha256));
    });
    const answer = moment.alignment;
    if (answer.kind === 'visual') {
      check(!!selectedFrame(moment) && observations.includes(answer.observation));
    } else {
      check((answer.kind === 'abstain' && answer.reason === 'unclear') ||
        (answer.kind === 'unavailable' && ['timeout', 'invalid_response', 'provider_error'].includes(answer.reason)));
    }
  }
}
