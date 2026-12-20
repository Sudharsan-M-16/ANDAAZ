import {readFileSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {isDeepStrictEqual as same} from 'node:util';
import {bound} from '../../frontend/src/books/catalog.ts';
import {ask,indexBooks} from '../../frontend/src/books/retrieval.ts';
import {inquire} from '../../frontend/src/books/inquiry.ts';
import {shelf,sha} from './reader.mjs';

const root='docs/evaluation/product/';
const cases=readFileSync(root+'questions.json');
assert.equal(sha(cases),'4e616501843681569169e9f548ee90c503efc871dfe7735c56d01dceea097099');
const study=JSON.parse(cases);
for(const [f,hash] of Object.entries(study.frozen))assert.equal(sha(readFileSync(f)),hash,f);
const chapters=await shelf(process.argv[2]),ix=indexBooks(chapters),names=['pasta','eggplant','noodles'];
const old=JSON.parse(readFileSync(root+'lookup-cases.json')).answer.map(([name,q,line,phrase])=>
  [names.indexOf(name),q,line===null?'unknown':phrase===null?'location':'stated',line===null?[]:[line],phrase?[phrase]:undefined]);
const groups={legacy:old,extended:study.cases};
assert.deepEqual([old.length,study.cases.length],[28,60]);
const inputs=old.concat(study.cases);
for(const [book,,intent,ids,details] of inputs){
  const lines=chapters[book].quotes;
  assert((intent==='unknown')===(ids.length===0)&&ids.every(n=>lines[n]));
  if(typeof details==='number')assert.equal(ids[0],details+(intent==='before'?-1:1));
  if(Array.isArray(details))assert(details.every(t=>ids.some(n=>lines[n].line.text.includes(t))));
}
function score(reader,[book,q,expected,targets,detail],id){
  const a=reader(ix,q,book);
  const intent=a.kind==='passages'?a.intent:a.kind;
  const rows=a.kind==='passages'?a.results:a.kind==='unknown'?[]:
    [{quote:a.kind==='stated'?a.value.context:a.evidence,prior:a.preceding,
      details:a.kind==='stated'?[a.value.measure,a.value.ingredientRef]:[]}];
  const anchor=a.anchor?.quote?.line;
  const parts=a.anchor?[a.anchor,...rows]:rows;
  const ids=rows.map(r=>r.quote.line);
  const spans=rows.flatMap(r=>r.details).map(d=>d.text);
  const extra=a.related??[];
  const support=parts.flatMap(p=>[p.quote,...p.details,...(p.prior?[p.prior]:[])]),refs=support.concat(extra);
  const invalid=refs.filter(ref=>ref.book!==book||!bound(chapters,ref)).length;
  const lexical=typeof detail==='number'?anchor===detail:Array.isArray(detail)?
    same(detail,intent==='stated'?spans.slice(0,1):spans):true;
  const precise=expected===intent&&ids.every(n=>targets.includes(n))&&
    (typeof detail==='number'?anchor===detail:!Array.isArray(detail)||(
      intent==='stated'?lexical:spans.length>0&&spans.every(t=>detail.includes(t))));
  const correct=precise&&same(ids,targets)&&lexical&&!invalid;
  return {id,source:names[book],expected,intent,correct,target:targets,lines:ids,anchor,
    details:spans,citations:support.length,secondary:extra.length,invalid,
    unexpected:intent!=='unknown'&&!precise,numeric:intent==='stated'&&!correct,
    refs:refs.map(r=>[r.line,r.from,r.to])};
}
function stats(rows){
  const n=pred=>rows.filter(pred).length;
  const total=key=>rows.reduce((sum,r)=>sum+Number(r[key]),0);
  return {count:rows.length,correct:n(r=>r.correct),positive:n(r=>r.expected!=='unknown'),
    answered:n(r=>r.intent!=='unknown'),supported:n(r=>r.expected!=='unknown'&&r.correct),
    negative:n(r=>r.expected==='unknown'),refused:n(r=>r.expected==='unknown'&&r.correct),
    citations:total('citations'),secondary:total('secondary'),invalid:total('invalid'),
    unexpected:total('unexpected'),unsupported_amounts:total('numeric'),failed:rows.filter(r=>!r.correct).map(r=>r.id)};
}
function compare(rows){
  const result={};
  for(const [name,fn] of [['baseline',ask],['revision',inquire]]){
    const cases=rows.map((r,id)=>score(fn,r,id));
    const group=key=>Object.fromEntries([...new Set(cases.map(r=>r[key]))].map(v=>[v,stats(cases.filter(r=>r[key]===v))]));
    result[name]={cases,totals:stats(cases),byRecording:group('source'),byIntent:group('expected')};
  }
  result.lost=result.baseline.cases.filter((r,i)=>r.correct&&!result.revision.cases[i].correct).map(r=>r.id);
  return result;
}
const data=Object.fromEntries(Object.entries(groups).map(([k,v])=>[k,compare(v)]));
const {legacy,extended}=data;
for(const [k,v] of Object.entries(data)){
  console.log(k,v.baseline.totals.correct,'to',v.revision.totals.correct,'of',v.revision.totals.count,'lost',v.lost);
  for(const r of v.revision.cases.filter(r=>!r.correct))console.log('Miss',r.id,r.expected,r.intent,r.lines,r.target);
}
function clock(reader){
  const samples=[];
  for(let i=0;i<20;i++)for(const [book,q] of inputs){
    const start=performance.now();
    reader(ix,q,book);
    samples.push(performance.now()-start);
  }
  samples.sort((a,b)=>a-b);
  return {n:samples.length,p95_ms:samples[Math.ceil(.95*samples.length)-1],max_ms:samples.at(-1)};
}
const bench={baseline:clock(ask),revision:clock(inquire),peakRSS_KiB:process.resourceUsage().maxRSS,node:process.version};
const s=extended.revision.totals;
const accept=legacy.baseline.totals.correct===27&&legacy.revision.totals.refused===17&&
  [legacy,extended].every(g=>!g.lost.length&&!g.revision.totals.unexpected&&!g.revision.totals.invalid&&
    !g.revision.totals.unsupported_amounts)&&
  s.positive===34&&s.negative===26&&s.refused===26&&s.supported>=Math.ceil(.9*s.positive)&&
  Object.entries(extended.revision.byIntent).every(([intent,r])=>intent==='unknown'||r.supported>extended.baseline.byIntent[intent].supported)&&
  names.every(n=>extended.revision.byRecording[n].supported>extended.baseline.byRecording[n].supported)&&
  bench.revision.p95_ms<=500;
const output={version:1,protocol:sha(readFileSync(root+'questions-protocol.md')),queries:sha(cases),
  evaluator:sha(readFileSync('scripts/product/questions.mjs')),implementation:sha(readFileSync('frontend/src/books/inquiry.ts')),
  speech:chapters.map(c=>c.speech),data,bench,accept};
const path=root+'questions-results.json';
if(process.argv[3]==='freeze')writeFileSync(path,JSON.stringify(output,null,1)+'\n',{flag:'wx'});
else if(process.argv[3]==='replay')assert.deepEqual({...JSON.parse(readFileSync(path)),bench},JSON.parse(JSON.stringify(output)));
else assert.equal(process.argv[3],'trial');
console.log('Revision',s,bench, 'accept',accept);
if(!accept)process.exitCode=1;
