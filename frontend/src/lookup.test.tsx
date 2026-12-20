import { expect, test } from 'vitest';
import recorded from '../../docs/evaluation/phase1-result.json';
import { inspectionPairs, readLesson, readPersonal } from './lesson';
import { matches, readMarkers, transcriptDigest } from './lookup';

const lesson = readLesson(recorded);

test('literal search includes uncued speech, preserves Unicode and treats markup as text', () => {
  const lines = lesson.transcript.utterances;
  expect(matches(lines, '  malDIVIAN lentil ')).toEqual([0]);
  expect(matches(lines, '.*')).toEqual([]);
  expect(matches(lines, '<img src=a>')).toEqual([]);
  expect(matches(lines, '  ')).toHaveLength(lines.length);
  expect(matches([{ ...lines[0], text: 'சேர் cafe\u0301' }], 'CAFÉ')).toEqual([0]);
});

test('inspection includes an abstention and refuses identical, reordered and foreign pairs', () => {
  const abstention = lesson.moments[4];
  const [a,b,c] = abstention.candidates;
  expect(inspectionPairs(abstention)).toEqual([[a,b],[a,c],[b,c]]);
  for (const change of [{ sha256: a.sha256 },{ source_sha256: '0'.repeat(64) },{ at_ms: a.at_ms - 1 }]) {
    expect(inspectionPairs({...abstention, candidates:[a,{ ...b, ...change }]})).toEqual([]);
  }
});

test('reject stale or unsafe private markers even if an index is syntactically well formed', async () => {
  const local = readPersonal({ ...lesson, moments: [], source: {
    role:'private', description:'Private recording', dish:'Recipe', start_ms:0, end_ms:64000,
    sha256:lesson.source.sha256, credit:'Creator',
  }});
  const hit = { line:4, term:'fry', at_ms:17200, end_ms:17700 };
  const index = { transcript_sha256:await transcriptDigest(local), hits:[hit] };
  expect(await readMarkers(index,local)).toEqual([hit]);
  for(const change of [{line:7},{line:-1},{at_ms:16499},{term:'ry'},{term:'<b>fry'},{term:'Fry'},
      {end_ms:20600},{end_ms:17200},{end_ms:17200.5},{unsupported:true}]) {
    await expect(readMarkers({...index,hits:[{...hit,...change}]},local)).rejects.toThrow();
  }
  await expect(readMarkers({...index,hits:[hit,hit]},local)).rejects.toThrow();
  const changed = structuredClone(local);
  changed.transcript.utterances[0].text += '!';
  await expect(readMarkers(index,changed)).rejects.toThrow();
});
