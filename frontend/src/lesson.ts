import source from '../../data/sources/mugu-bondibai.json' with { type: 'json' };
import observations from '../../data/visual-observations.json' with { type: 'json' };
import patterns from '../../data/measure-patterns.json' with { type: 'json' };

export type Line = { start_ms: number; end_ms: number; text: string };
type Frame = { frame_id: string; at_ms: number; source_sha256: string; sha256: string };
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
  source: typeof source;
  video_sha256: string;
  transcript: {
    source_sha256: string;
    provenance: { kind: 'asr'; engine: string; version: string };
    utterances: Line[];
  };
  provider: { route: string; model: string };
  moments: Moment[];
};

const headings = {
  fry: 'Fry', hydrate: 'Add water', soften: 'Boil until soft', stir: 'Stir in',
  mix: 'Mix', thicken: 'Watch for thickening', season: 'Add the spices',
  pour: 'Pour', set: 'Cool and set', action: 'Cooking cue',
};

export function heading(moment: Moment, text: string) {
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

export type Playback = { lesson: Lesson; video: string; image: (frame: Frame) => string };

// Use the exact bytes checked by Fetch. A stale or partially copied lesson must
// never pair a valid observation with the wrong photograph or recording.
export async function verifyMedia(lesson: Lesson, signal: AbortSignal): Promise<Playback> {
  async function checked(path: string, digest: string) {
    const bytes = Array.from({ length: 32 }, (_, i) => parseInt(digest.slice(2 * i, 2 * i + 2), 16));
    const response = await fetch('/lesson/' + path, {
      integrity: 'sha256-' + btoa(String.fromCharCode(...bytes)),
      cache: 'no-store', redirect: 'error', signal,
    });
    check(response.ok);
    return response.blob();
  }
  const frames = lesson.moments.flatMap(moment => selectedFrame(moment) ?? []);
  const [clip, ...stills] = await Promise.all([
    checked('clip.webm', lesson.video_sha256),
    ...frames.map(frame => checked('frame-' + frame.at_ms + '.jpg', frame.sha256)),
  ]);
  signal.throwIfAborted();
  const video = URL.createObjectURL(clip);
  const images = new Map(frames.map((frame, i) => [frame, URL.createObjectURL(stills[i])]));
  signal.addEventListener('abort', () => {
    URL.revokeObjectURL(video);
    images.forEach(url => URL.revokeObjectURL(url));
  }, { once: true });
  function image(frame: Frame) {
    const url = images.get(frame);
    if (!url) throw new Error('Missing verified frame');
    return url;
  }
  return { lesson, video, image };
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
  const { transcript, moments, provider } = lesson;
  check(lesson.schema_version === 1 && isDigest(lesson.video_sha256)
    && lesson.source.sha256 === source.sha256
    && lesson.source.start_ms === source.start_ms && lesson.source.end_ms === source.end_ms
    && lesson.source.license.id === source.license.id && lesson.source.license.status === 'verified'
    && lesson.source.creator === source.creator && transcript.source_sha256 === source.sha256
    && transcript.provenance.kind === 'asr' && transcript.provenance.engine === 'faster-whisper'
    && typeof provider.model === 'string' && typeof provider.route === 'string');
  const lines = transcript.utterances;
  check(Array.isArray(lines) && lines.length > 0 && lines.length <= 200);
  let end = source.start_ms;
  for (const line of lines) {
    check(Number.isInteger(line.start_ms) && Number.isInteger(line.end_ms)
      && end <= line.start_ms && line.start_ms < line.end_ms && line.end_ms <= source.end_ms
      && typeof line.text === 'string' && !!line.text.trim() && line.text.length <= 500);
    end = line.end_ms;
  }
  check(Array.isArray(moments) && moments.length > 0 && moments.length <= 9);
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
  return { ...lesson, source };
}
