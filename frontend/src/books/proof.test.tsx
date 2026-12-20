import {describe,expect,it} from 'vitest';
import {hex,type Chapter} from './catalog';
import {checkProof,checkRow,decodeReview} from './proof';

const ch:Chapter={
  origin:{title:'Example',source:'a'.repeat(64),proxy:'b'.repeat(64),credit:'Test',length_ms:30000,offset_ms:0,
    language:'ta-en',kind:'HUMAN',engine:null,revision:'c'.repeat(64)},
  speech:'d'.repeat(64),navigation:{version:'operations-1',binding:'e'.repeat(64),proxy_sha256:'b'.repeat(64),items:[],unindexed:[]},
  decisions:[],replays:[],quotes:[
    {line:{text:'🍲 Two spoons ghee.',start_ms:0,end_ms:1200},words:[]},
    {line:{text:'கொஞ்சம் உப்பு.',start_ms:2000,end_ms:3200},words:[]}
  ]
};
const run='00112233-4455-4677-8899-aabbccddeeff';
const first={run,id:'c01',kind:'HUMAN',speech:ch.speech,category:'EXPLICIT_QUANTITY',line:0,
  shift:0,begin:2,end:17,quote:'Two spoons ghee',spans:['s0001:2-17'],start:0,stop:1200,
  precision:'SEGMENT',support:'STATED',unknowns:[],frames:[],window:[0,6200],
  amount:{ingredient:'ghee',value:'2',unit:'spoon',unit_status:'KNOWN',source_type:'STATED',source_span_id:'s0001:2-17',correction_id:null}};
const second={...first,id:'c02',category:'DEICTIC_QUANTITY',line:1,begin:0,end:7,spans:['s0002:0-7'],quote:'கொஞ்சம்',
  start:2000,stop:3200,amount:null,support:'UNKNOWN',unknowns:['NOT_STATED'],window:[0,8200],
  frames:[{id:'c02-f01',at:2500,quality:'OK'}]};
const bytes=(row:unknown)=>new TextEncoder().encode(JSON.stringify(row));
const header={version:1,source:ch.origin.source,proxy:ch.origin.proxy,speech:ch.speech,run,omitted:0,rows:['a'.repeat(64),'b'.repeat(64)]};

describe('isolated private cues',()=>{
  it('keeps Unicode offsets, source identity and timing',()=>{
    const a=checkRow(ch,header,first,1),b=checkRow(ch,header,second,2);
    expect(a.evidence.text).toBe('Two spoons ghee');
    expect(a.amount?.amount.unit).toBe('spoon');
    expect(b.evidence.text).toBe('கொஞ்சம்');
    expect(b.frames[0].at).toBe(2500);
    const draft={...ch,origin:{...ch.origin,kind:'DRAFT' as const}};
    const trimmed={...second,kind:'ASR',shift:2,spans:['s0002:2-9']};
    expect(checkRow(draft,header,trimmed,2).evidence.from).toBe(0);
    expect(()=>checkRow(draft,header,{...first,kind:'ASR'},1)).toThrow();
  });
  it('separates damaged envelopes from a single bad claim',async()=>{
    const headerBytes=bytes({...header,rows:[await hex(bytes(first)),await hex(bytes(second)),null]});
    const seal=await hex(headerBytes);
    const surviving=await decodeReview(ch,headerBytes,seal,i=>i===1?bytes({...first,amount:null}):bytes(second));
    expect(surviving.rows.map(r=>r?.id)).toEqual([undefined,'c02',undefined]);
    await expect(decodeReview(ch,headerBytes,'0'.repeat(64),()=>bytes(first))).rejects.toThrow();
    const without=await decodeReview(ch,headerBytes,seal,i=>{if(i===2) throw Error('absent');return bytes(first);});
    expect(without.rows.map(r=>r?.id)).toEqual(['c01',undefined,undefined]);
    for(const patch of [{run:'x'},{version:2},{rows:['bad']},{source:ch.origin.proxy},{proxy:ch.origin.source},{speech:'a'.repeat(64)},{rows:Array(13).fill(null)},{omitted:-1}]){
      expect(()=>checkProof(ch,{...header,...patch})).toThrow();
    }
  });
  it('rejects swapped links, altered wording and ambiguous evidence',()=>{
    for(const patch of [{id:'c02'},{run:'fake'},{remark:'extra'},{kind:'ASR'},{speech:'a'.repeat(64)},{begin:3},{end:14},
      {start:100},{stop:0},{precision:'WORD'},{spans:['s0001:2-17','s0001:2-17']},{quote:'Seven spoons'},
      {spans:['s0002:2-17']},{amount:null},{amount:{...first.amount,source_span_id:'s0002:2-17'}},
      {shift:2},{frames:second.frames},{unknowns:['ASR_UNCLEAR']}]) {
      expect(()=>checkRow(ch,header,{...first,...patch},1)).toThrow();
    }
    for(const patch of [{unknowns:[]},{support:'STATED'},{frames:[...second.frames,...second.frames]},
      {frames:[{...second.frames[0],at:8300}]},{frames:[{...second.frames[0],id:'c01-f01'}]},{window:[2,1]}]) {
      expect(()=>checkRow(ch,header,{...second,...patch},2)).toThrow();
    }
  });
});
