import type { PersonalLesson } from './lesson';

export type Decision = {
  cue: number; utterance_index: number; checksum: string; revision: number;
  amount: { ingredient: string; value: string; unit: string } | null;
};
export type OwnerView = {
  version: 'owner-view-v1'; result_sha256: string; source_sha256: string;
  revision: number; decisions: Decision[];
};

const units = new Set(['cup','tablespoon','teaspoon','spoon','gram','kg','ml','litre','piece','pinch']);

function shape(value: unknown, fields: string[]) {
  return value && typeof value === 'object' && !Array.isArray(value) &&
    Object.keys(value).length === fields.length && fields.every(key => Object.hasOwn(value, key));
}

function isMeasurement(amount: NonNullable<Decision['amount']>, words: string) {
  if (!shape(amount, ['ingredient','value','unit'])) return false;
  const { ingredient, value, unit } = amount;
  return typeof ingredient === 'string' && ingredient.length <= 64 &&
    /^[a-zA-Z]+( [a-zA-Z]+){0,4}$/.test(ingredient) && typeof value === 'string' &&
    /^([1-9][0-9]{0,5}(\.[0-9]{1,6})?|0\.[0-9]{1,6})$/.test(value) && Number(value) > 0 &&
    units.has(unit) && new RegExp('(?<![\\p{L}\\p{N}_])' + ingredient + '(?![\\p{L}\\p{N}_])', 'iu').test(words);
}

// Only a single latest entry per cue may leave the journal. The Python reader verifies
// the full chain. The file viewer checks its reduced copy against the verified result.
export function readReview(value: unknown, lesson: PersonalLesson, resultHash: string): OwnerView {
  const view = value as OwnerView;
  if (!shape(view, ['version','result_sha256','source_sha256','revision','decisions']) ||
    view.version !== 'owner-view-v1' || lesson.source.role !== 'private' ||
    view.result_sha256 !== resultHash || !/^[a-f0-9]{64}$/.test(resultHash) ||
    view.source_sha256 !== lesson.source.sha256 || !Number.isSafeInteger(view.revision) ||
    view.revision < 1 || view.revision > 1000 || !Array.isArray(view.decisions) ||
    !view.decisions.length || view.decisions.length > lesson.moments.length) {
    throw Error('Unbound owner review');
  }
  const revisions = new Set<number>();
  const checksums = new Set<string>();
  let previous = 0;
  for (const entry of view.decisions) {
    const moment = entry && lesson.moments[entry.cue-1];
    if (!shape(entry, ['cue','utterance_index','revision','checksum','amount']) ||
      !Number.isSafeInteger(entry.cue) || entry.cue <= previous || !moment ||
      entry.utterance_index !== moment.utterance_index ||
      moment.amounts.some(a => a.kind === 'stated' && !/\b(minutes?|seconds?|hours?)\b/i.test(a.quote)) ||
      typeof entry.checksum !== 'string' || !/^[a-f0-9]{64}$/.test(entry.checksum) ||
      checksums.has(entry.checksum) || !Number.isSafeInteger(entry.revision) ||
      entry.revision < 1 || entry.revision > view.revision || revisions.has(entry.revision) ||
      (entry.amount !== null && !isMeasurement(entry.amount, lesson.transcript.utterances[entry.utterance_index].text))) {
      throw Error('Invalid review decision');
    }
    previous = entry.cue;
    revisions.add(entry.revision);
    checksums.add(entry.checksum);
  }
  if (!revisions.has(view.revision)) throw Error('Incomplete owner review');
  return view;
}
