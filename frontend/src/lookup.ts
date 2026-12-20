import type { Line, PersonalLesson } from './lesson';

export type WordMarker = { line: number; term: string; at_ms: number; end_ms: number };

// Literal lookup over source text, including lines with no detector or model result.
export function matches(lines: Line[], input: string) {
  const query = input.trim().normalize().toLowerCase();
  return lines.flatMap((line, i) =>
    line.text.normalize().toLowerCase().includes(query) ? [i] : []);
}

// Match the private producer's fingerprint([transcript]) encoding, including non-ASCII.
export async function transcriptDigest(lesson: PersonalLesson) {
  const json = JSON.stringify([lesson.transcript], (_, item) =>
    item && typeof item === 'object' && !Array.isArray(item)
      ? Object.fromEntries(Object.keys(item).sort().map(key => [key, item[key]])) : item);
  const bytes = new TextEncoder().encode(json.replace(/[\u007f-\uffff]/g,
    c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')));
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
}

// Only the local build can supply this optional index. Python checks the complete
// word clock, while the portable player checks its binding and each displayed hit.
export async function readMarkers(value: unknown, lesson: PersonalLesson): Promise<WordMarker[]> {
  const raw = value as { transcript_sha256: string; hits: WordMarker[] };
  if (!raw || Object.keys(raw).length !== 2 || !Array.isArray(raw.hits) || raw.hits.length > 3600 ||
    raw.transcript_sha256 !== await transcriptDigest(lesson)) throw Error('Unbound word index');
  let previous = 0;
  for (const hit of raw.hits) {
    const line = hit && lesson.transcript.utterances[hit.line];
    if (!line || Object.keys(hit).length !== 4 || !Number.isSafeInteger(hit.line) ||
      !Number.isSafeInteger(hit.at_ms) || !Number.isSafeInteger(hit.end_ms) ||
      hit.at_ms < previous || hit.at_ms < line.start_ms || hit.end_ms > line.end_ms || hit.at_ms >= hit.end_ms ||
      typeof hit.term !== 'string' || !/^[a-zA-Z]{1,40}$/.test(hit.term) ||
      !line.text.split(/\s+/).some(word => word.replace(/^[.,:;!?()"“”]+|[.,:;!?()"“”]+$/g,'') === hit.term)) {
      throw Error('Invalid word marker');
    }
    previous = hit.end_ms;
  }
  return raw.hits;
}
