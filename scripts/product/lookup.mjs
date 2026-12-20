// Exercise the very same search, answer and citation code as the local browser.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { bound, validateCatalog } from '../../frontend/src/books/catalog.ts';
import { ask, indexBooks, lookup } from '../../frontend/src/books/retrieval.ts';

const {records, trials, names}=JSON.parse(readFileSync(0,'utf8'));
const {chapters}=await validateCatalog(records);
assert.deepEqual(names,['pasta','eggplant','noodles']);
assert.equal(chapters.length,names.length);
const start=performance.now();
const ix=indexBooks(chapters);
const indexMs=performance.now()-start;
const timings=[];
const probes=trials.retrieval.map(([name,query,labels])=>{
  const book=names.indexOf(name);
  assert.ok(book>=0&&labels.length&&labels.every(l=>chapters[book].quotes[l]));
  const measure=literal=>{
    const ids=lookup(ix,query,book,literal).slice(0,5).map(r=>r.line);
    const hits=labels.filter(l=>ids.includes(l));
    return {ids,hits,hit:Number(hits.length>0),correct:hits.length,
      missed:labels.filter(l=>!hits.includes(l))};
  };
  return {name,labels:labels.length,literal:measure(true),concept:measure(false)};
});
for(let pass=0;pass<50;pass++) for(const [,q] of trials.retrieval){
  const t=performance.now();
  lookup(ix,q).slice(0,5);
  timings.push(performance.now()-t);
}
timings.sort((a,b)=>a-b);
const answers=trials.answer.map(([name,question,line,phrase])=>{
  const book=names.indexOf(name);
  assert.ok(book>=0 && (line===null||chapters[book].quotes[line]));
  if(phrase!==null) assert.ok(chapters[book].quotes[line].line.text.includes(phrase));
  const a=ask(ix,question,book);
  const refs=a.kind==='unknown'?[]:a.kind==='stated'?
      [a.value.measure,a.value.ingredientRef,a.value.context]:[a.evidence];
  const valid=refs.filter(r=>bound(chapters,r)&&r.book===book&&r.line===line).length;
  const exact=a.kind==='stated'&&phrase===a.value.measure.text;
  const expected=line===null?'unknown':phrase===null?'location':'stated';
  const correct=expected===a.kind&&valid===refs.length&&(a.kind!=='stated'||exact);
  return {name,expected,actual:a.kind,correct,valid,citations:refs.length,
    invalid:refs.filter(r=>!bound(chapters,r)).length, unsupported:Number(a.kind==='stated'&&!correct),
    source:refs[0]?.line??null, spans:refs.map(r=>[r.from,r.to])};
});
const count=(rows,fn)=>rows.reduce((sum,r)=>sum+Number(fn(r)),0);
function results(name){
  const r=probes.filter(p=>!name||p.name===name), qa=answers.filter(p=>!name||p.name===name);
  const c=(method)=>({queries:r.length,hits:count(r,p=>p[method].hit),
      positives:count(r,p=>p.labels),recovered:count(r,p=>p[method].correct)});
  const by=t=>qa.filter(p=>p.expected===t);
  return {literal:c('literal'),concept:c('concept'),
    lost:count(r,p=>p.literal.hits.some(i=>!p.concept.hits.includes(i))),
    tasks:qa.length,answered:count(qa,p=>p.actual!=='unknown'),
    correct:count(qa,p=>p.correct),refusals:by('unknown').length, correctRefusals:count(by('unknown'),p=>p.correct),
    locations:by('location').length, correctLocations:count(by('location'),p=>p.correct),
    stated:by('stated').length, correctMeasures:count(by('stated'),p=>p.correct),
    citations:count(qa,p=>p.citations),correctCitations:count(qa,p=>p.valid),
    unsupported:count(qa,p=>p.unsupported),invalid:count(qa,p=>p.invalid)};
}
const report={names,lines:ix.rows.length,edges:ix.relationships.length,probes,answers,
   totals:results(),perRecording:Object.fromEntries(names.map(n=>[n,results(n)])),
   timings:{node:process.version,queries:timings.length,p95Ms:timings[Math.ceil(.95*timings.length)-1],
      indexMs,maxMs:timings.at(-1),peakRssKiB:process.resourceUsage().maxRSS}};
console.log(JSON.stringify(report));
