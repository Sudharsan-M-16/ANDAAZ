import {expect,it} from 'vitest';
import {fingerprint,validateCatalog,type Chapter,type Shelf} from './catalog';
import {type Observation} from './observations';
import {ask,indexBooks} from './retrieval';
import {extract} from './Export';

type Choice=Observation['choice'];
const word={begin:0,finish:3,at_ms:0,end_ms:250};
const op={
  window:{word:0,start_ms:0,stop_ms:1500,times:[0,500,875,1125],outside_line:[1125]},
  scope:'mention' as const,event:{...word,line:0,term:'Add',word:0,qualified:false}
};
async function build(update:Partial<Choice>={}){
  const c:Chapter={
    origin:{title:'Test',source:'1'.repeat(64),proxy:'2'.repeat(64),credit:'Test only',length_ms:30000,
      offset_ms:0,language:'en',kind:'HUMAN',engine:null,revision:'b'.repeat(64)},
    navigation:{version:'operations-1',proxy_sha256:'2'.repeat(64),binding:'c'.repeat(64),items:[op],unindexed:[]},
    speech:'',decisions:[],replays:[],quotes:[{line:{start_ms:0,end_ms:1000,text:'Add salt.'},words:[word]}],
  };
  c.speech=await fingerprint(c.origin,c.quotes);
  const choice:Choice={
    operation:'OBSERVE',line:1,word:0,subject:await fingerprint('owner-views-1',c.origin.proxy,c.speech,op),
    frames:[{at_ms:0,detail:'unknown'},{at_ms:875,detail:'tool'},{at_ms:1125,detail:'pieces'}],
    missing:null,...update,
  };
  const revision=3,checksum='d'.repeat(64);
  const row={choice,revision,checksum,seal:await fingerprint('owner-pairing-1',choice,revision,checksum)};
  c.observations=[row];
  const shelf:Shelf={version:'private-books-3',chapters:[c]};
  return {shelf,row,c};
}

it('links a spoken line, individual action and original pictures without asserting a quantity',async()=>{
  const {shelf,row}=await build();
  const index=indexBooks((await validateCatalog(shelf)).chapters);
  const doc=extract(index,0);
  expect(doc.version).toBe('transcript-extract-4');
  expect(doc.statements[0].ownerViews).toEqual([row]);
  expect(doc.statements[0].stated).toBeNull();
  expect(ask(index,'What can I see at action 1?',0)).toMatchObject({
    kind:'views',evidence:{text:'Add salt.',line:0},action:0,focus:875,revision:3,checksum:row.checksum
  });
  for(const q of ['How much salt?','What can I see at action 2?','What can I see at action 1? safe?', 'Is it done?'])
    expect(ask(index,q,0).kind).toBe('unknown');
});

it('requires an established focus for a visual lookup',async()=>{
  for(const {shelf} of [
    await build({frames:[],missing:'occluded'}),
    await build({frames:[{at_ms:0,detail:'tool'},{at_ms:500,detail:'unknown'}]}),
  ])expect(ask(indexBooks((await validateCatalog(shelf)).chapters),'What can I see at action 1?',0).kind).toBe('unknown');
});

it('refuses a changed claim, duplicate, or a downgraded playback archive',async()=>{
  const {shelf,row,c}=await build();
  await expect(validateCatalog({...shelf,version:'private-books-2'})).rejects.toThrow();
  row.choice.frames[0].detail='bubbles';
  await expect(validateCatalog(shelf)).rejects.toThrow();
  row.choice.frames[0].detail='unknown';
  c.observations=[row,row];
  await expect(validateCatalog(shelf)).rejects.toThrow();
});

it('rejects invalid observations even with matching seals',async()=>{
  const {row:{choice:{frames:[a,b]}}}=await build();
  for(const update of [
    {word:1},{line:2},{subject:'d'.repeat(64)},{frames:[]},{frames:[a]},
    {frames:[b,a]},{frames:[a,a]},{frames:[a,{...b,at_ms:375}]},
    {frames:[a,{...b,detail:'__proto__'}]},{missing:'inconclusive'},
    {missing:'constructor',frames:[]},{extra:'a suggested amount'},
  ]){
    const {shelf}=await build(update as Partial<Choice>);
    await expect(validateCatalog(shelf)).rejects.toThrow();
  }
});
