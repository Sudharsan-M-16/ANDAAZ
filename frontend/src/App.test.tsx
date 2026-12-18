import { expect, test } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import recorded from '../../docs/evaluation/phase1-result.json';
import { App, Player } from './App';
import { amountUnknown, clock, earlierFrame, heading, leadIn, readLesson, readPersonal, selectedFrame } from './lesson';
import fieldTest from '../../evals/results/result.json';
import type { Lesson } from './lesson';

test('does not imply readiness or show controls before loading a lesson', () => {
  const html = renderToStaticMarkup(<App />);
  expect(html).toContain('ANDAAZ');
  expect(html).toContain('Opening the local recording');
  expect(html).not.toContain('<button');
  expect(html).not.toContain('<video');
});

test('renders the actual validated lesson and preserves approximations', () => {
  const lesson = readLesson(recorded);
  const html = renderToStaticMarkup(<Player lesson={lesson} video="/lesson/clip.webm"
    image={frame => '/lesson/frame-' + frame.at_ms + '.jpg'} />);
  expect(html).toContain(lesson.source.dish);
  expect(html).toContain('about a tablespoon');
  expect(html).toContain('Speech only');
  expect(html).toContain('Original speech');
  expect(html).toContain('AI observation');
  expect(html).toContain('Auto-transcribed');
  expect(html).toContain(lesson.source.creator);
  expect(html).toContain(lesson.source.license.url);
  expect(html).toContain('/lesson/captions.vtt');
  expect(clock(30750, true)).toBe('0:30.750');
  expect(clock(64000)).toBe('1:04');
  expect(selectedFrame(lesson.moments[1])?.at_ms).toBe(30750);
  expect(heading(lesson.moments[1], 'Add water.')).toBe('Add water');
});

test('distinguishes a measured duration from a missing ingredient amount', () => {
  const lesson = readLesson(recorded);
  expect(lesson.moments.filter(amountUnknown)).toHaveLength(5);
  expect(lesson.moments[4].amounts).toEqual([{ kind: 'stated', quote: 'a minute' }]);
  expect(leadIn(lesson.moments[4], lesson.transcript.utterances[8], 0)).toBe(42300);
  expect(leadIn(lesson.moments[1], lesson.transcript.utterances[5], 0)).toBe(28750);
});

test('renders the second licensed excerpt with the correct source and an explicit warning', () => {
  const lesson = readLesson(fieldTest);
  expect(lesson.source.start_ms).toBe(119000);
  const html = renderToStaticMarkup(<Player lesson={lesson} video="/held-out/clip.webm"
    image={frame => '/held-out/frame-' + frame.at_ms + '.jpg'} />);
  expect(html).toContain('africaricecenter');
  expect(html).toContain('Unverified AI description');
  expect(html).toContain('/held-out/captions.vtt');
  expect(html).toContain('0:06.750');
});

test('pairs only an earlier, distinct, same-source candidate with a real selection', () => {
  const lesson = readLesson(recorded);
  const moment = structuredClone(lesson.moments[1]);
  expect(earlierFrame(moment)?.at_ms).toBe(29375);
  expect(earlierFrame(lesson.moments[4])).toBeUndefined();
  const before = moment.candidates[1], target = moment.candidates[2];
  for (const change of [{ at_ms: target.at_ms }, { at_ms: target.at_ms + 1 },
      { source_sha256: '0'.repeat(64) }, { sha256: target.sha256 }]) {
    expect(earlierFrame({ ...moment, candidates: [ { ...before, ...change }, target ] })).toBeUndefined();
  }
  expect(earlierFrame({ ...moment, candidates: [before] })).toBeUndefined();
});

const invalid: [string, (lesson: Lesson) => void][] = [
  ['source mismatch', x => { x.source.sha256 = '0'.repeat(64); }],
  ['unverified license', x => { x.source.license.status = 'pending'; }],
  ['substituted source link', x => { x.source.original_url = 'https://example.invalid'; }],
  ['mislabeled SDK', x => { x.provider.route = 'some other SDK'; }],
  ['wrong model', x => { x.provider.digest = '1'.repeat(64); }],
  ['fabricated frame', x => { x.moments[0].alignment = { kind: 'visual', frame_id: 'D', observation: 'Bubbles cover the surface.' }; }],
  ['wrong time', x => { x.moments[1].candidates[1].at_ms = -1; }],
  ['time inside utterance but off sampled grid', x => { x.moments[1].candidates[1].at_ms += 1; }],
  ['invalid clip digest', x => { x.video_sha256 = 'unverified'; }],
  ['wrong utterance', x => { x.moments[0].utterance_index = 500; }],
  ['extra quantity', x => { x.moments[0].amounts = [{ kind: 'stated', quote: 'five cups' }]; }],
  ['stripped approximation', x => { x.moments[0].amounts = [{ kind: 'stated', quote: 'a tablespoon' }]; }],
  ['fraction of a compound measure', x => { x.moments[1].amounts[1] = { kind: 'stated', quote: 'half cups' }; }],
  ['quantity from an unrelated phrase', x => { x.moments[0].amounts = [{ kind: 'stated', quote: 'butter' }]; }],
  ['quantity in visual text', x => { x.moments[0].alignment = { kind: 'visual', frame_id: 'A', observation: 'Cook for 20 minutes.' }; }],
  ['duration in words in visual text', x => { x.moments[0].alignment = { kind: 'visual', frame_id: 'A', observation: 'Cook for two minutes.' }; }],
  ['bad timestamp order', x => { x.transcript.utterances[3].end_ms = 1; }],
];
test.each(invalid)('refuses %s', (_, change) => {
  const edited = structuredClone(readLesson(recorded));
  change(edited);
  expect(() => readLesson(edited)).toThrow();
});

test('private files keep rights, typed text and no public routes even with no detected cue', () => {
  const lesson = readLesson(recorded);
  const local = {
    ...lesson, moments: [], source: {
      role: 'private', description: 'Private recording', credit: 'Owner <script>invalid()</script>',
      sha256: lesson.source.sha256, start_ms: 0, end_ms: 64000, dish: 'Sample',
    }
  };
  expect(() => readLesson(local)).toThrow();
  expect(() => readPersonal(lesson)).toThrow();
  const html = renderToStaticMarkup(<Player lesson={readPersonal(local)} video="blob:private"
    image={() => 'blob:private'} captions="blob:cc" />);
  expect(html).toContain('Private lesson');
  expect(html).toContain('No visual cues');
  expect(html).toContain('&lt;script&gt;');
  expect(html).not.toMatch(/<a |<script>|CC BY|href=|\/lesson\//);
});
