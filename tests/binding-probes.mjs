// Synthetic and development-only. Never write raw transcripts to an evidence receipt.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {bound, fingerprint, validateCatalog} from '../frontend/src/books/catalog.ts';
import {ask, indexBooks} from '../frontend/src/books/retrieval.ts';

function load(path,hash){
  const bytes=readFileSync(path);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),hash);
  return JSON.parse(bytes);
}
const cases=load('tests/binding-cases.json','452c6ba9cca479daee9889b3ec054e31b2a7f367151461ac18d5343f13ffefed');
const probes=load('docs/evaluation/product/lookup-cases.json','23825f9a6d64762b88285b2cc1b07f32833bb988e0448a18881f03504f08fe51');
const tests=[];
for(const phase of ['single','compound','decline']){
  for(const [i,[language,text,...args]] of cases[phase].entries()){
    const lines=typeof text==='string'?[text]:text;
    const goals=phase==='compound'?args:[args];
    for(const [j,[word,phrase]] of goals.entries()){
      tests.push({id:phase+'-'+i+'-'+j,language,lines,question:'How much '+word+'?',word,phrase:phrase??null});
    }
  }
}
const all={};
async function library({language,lines},kind){
  const origin={title:'Test',credit:'Synthetic probes only',source:'a'.repeat(64),proxy:'b'.repeat(64),length_ms:30000,offset_ms:0,
    language,kind,engine:kind==='DRAFT'?'Synthetic test':null,revision:'c'.repeat(64)};
  const quotes=lines.map((text,i)=>({line:{start_ms:i*4000,end_ms:i*4000+3900,text},words:[]}));
  const chapter={origin,quotes,speech:await fingerprint(origin,quotes),navigation:{version:'operations-1',
    proxy_sha256:origin.proxy,binding:'d'.repeat(64),items:[],unindexed:[]},decisions:[],replays:[]};
  const {chapters}=await validateCatalog({version:'private-books-1',chapters:[chapter]});
  return indexBooks(chapters);
}
const warm=[];
for(const t of tests){
  const ix=await library(t,'HUMAN');
  const response=ask(ix,t.question,0);
  const r=response.kind==='stated'?response.value:null;
  const refs=r?[r.measure,r.ingredientRef,r.context]:[];
  const valid=refs.filter(ref=>bound(ix.books,ref)).length;
  const correct=t.phrase!==null?!!r&&r.measure.text===t.phrase&&r.ingredientRef.text===t.word&&
    r.context.text===t.lines[0]&&valid===3&&r.measure.line===0&&r.ingredientRef.line===0:response.kind==='unknown';
  const blocked=[];
  for(const kind of ['DRAFT','NOTES']){
    if(ask(await library(t,kind),t.question,0).kind!=='unknown') blocked.push(kind);
  }
  all[t.id]={language:t.language,expected:t.phrase?'stated':'unknown',actual:response.kind,correct,
    valid,total:refs.length,invalidRole:blocked};
  warm.push([ix,t.question]);
}
const totals={};
for(const [id,row] of Object.entries(all)){
  const key=id.split('-')[0]+'-'+row.language;
  const group=totals[key]??={correct:0,n:0};
  group.n++;group.correct+=Number(row.correct);
}
const source=JSON.parse(readFileSync(0,'utf8'));
const {chapters}=await validateCatalog(source);
const names=['pasta','eggplant','noodles'];
assert.equal(chapters.length,3);
const ix=indexBooks(chapters);
const links={2:[3],3:[0],4:[4],5:[3],14:[11],15:[8],23:[15,16],26:[5,6,9,11]};
const related=probes.answer.map(([name,q],id)=>{
  const book=names.indexOf(name);
  const response=ask(ix,q,book);
  const refs=response.related??[];
  const expected=links[id]??[];
  return {id,name,expected,actual:refs.map(r=>r.line),
    correct:refs.filter(r=>bound(chapters,r)&&r.book===book&&expected.includes(r.line)).length};
});
const ms=[];
for(let i=0;i<30;i++) for(const [index,q] of warm){
  const t=performance.now();
  ask(index,q,0);
  ms.push(performance.now()-t);
}
ms.sort((a,b)=>a-b);
console.log(JSON.stringify({totals,all,related,profile:{queries:ms.length,p95Ms:ms[Math.ceil(ms.length*0.95)-1],
  peakRssKiB:process.resourceUsage().maxRSS,node:process.version}}));
