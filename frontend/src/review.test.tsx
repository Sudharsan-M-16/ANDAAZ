import { expect, test } from 'vitest';
import recorded from '../../docs/evaluation/phase1-result.json';
import { readPersonal } from './lesson';
import { readReview } from './review';

const lesson = readPersonal({ ...recorded, source: {
  role:'private', description:'Private recording', dish:'Test', start_ms:0, end_ms:64000,
  sha256:recorded.source.sha256, credit:'Example',
}});
const seal = 'b'.repeat(64);
const amount = { value:'0.5', unit:'cup', ingredient:'sugar' };
const item = { cue:4, utterance_index:7, checksum:'f'.repeat(64), revision:4, amount };
const snapshot = { version:'owner-view-v1', revision:4, source_sha256:lesson.source.sha256,
  result_sha256:seal, decisions:[item] };

test('only the private result, cue and spoken ingredient can receive a review',()=>{
  expect(readReview(snapshot,lesson,seal).decisions).toEqual([item]);
  expect(readReview({...snapshot,decisions:[{...item,amount:null}]},lesson,seal)
    .decisions[0].amount).toBeNull();
  for (const patch of [
    {revision:5}, {revision:0}, {version:1}, {reviewer:'private'}, {decisions:[]},
    {source_sha256:seal}, {result_sha256:item.checksum}, {decisions:[item,item]},
    {decisions:[{...item,cue:1,utterance_index:4,amount:null}]},
  ]) expect(()=>readReview({...snapshot,...patch},lesson,seal)).toThrow();
  for (const change of [
    {cue:3},{cue:4.5},{utterance_index:6},{checksum:'bogus'},{reason:'private'},
    {amount:{...amount,unit:'mug'}},{amount:{...amount,value:'0.00'}},
    {amount:{...amount,ingredient:'butter'}},{amount:{...amount,ingredient:'sug'}},
    {amount:{...amount,value:'0.5\n'}},{amount:{...amount,value:1}},
    {amount:{...amount,ingredient:'<b>sugar</b>'}},{amount:{...amount,note:'invalid'}},
  ]) expect(()=>readReview({...snapshot,decisions:[{...item,...change}]},lesson,seal)).toThrow();
});
