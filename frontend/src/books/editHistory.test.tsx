import {expect,it} from 'vitest';
import {verifyEdits} from './editHistory';
import type {Chapter} from './catalog';

function records():Pick<Chapter,'replays'|'decisions'|'observations'>{
  return {
    replays:[0,1].map(i=>({line:i,at_ms:125*i,revision:i+1,checksum:String(i).repeat(64)})),
    decisions:[0,1].map(i=>({utterance_index:i,cue:i+1,amount:null,revision:i+1,checksum:String(i+4).repeat(64)})),
  };
}

it('keeps the two independent journals separate',()=>{
  expect(()=>verifyEdits(records())).not.toThrow();
  expect(()=>verifyEdits({decisions:[],replays:[]})).not.toThrow();
});
it('rejects a reused review subject',()=>{
  const input=records();
  input.decisions[0].cue=input.decisions[1].cue;
  expect(()=>verifyEdits(input)).toThrow();
});
for(const field of ['revision','checksum'] as const){
  for(const collection of ['replays','decisions'] as const){
    it('rejects shared '+field+' in '+collection,()=>{
      const input=records();
      const [first,second]=input[collection];
      Object.assign(first,{[field]:second[field]});
      expect(()=>verifyEdits(input)).toThrow();
    });
  }
}
