import {bound,cite,insist,leadIn,type Citation} from './catalog.ts';
import {ask,type Answer,type Lookup} from './retrieval.ts';
import {measurements} from './measurements.ts';
import {normalizedLabel,type Measurement} from './amounts.ts';
import {network} from './network.ts';

export function extract(index:Lookup,book:number,amounts:Measurement[]=[]){
  const ch=index.books[book];
  insist(amounts.every(a=>a.evidence.book===book&&a.evidence.kind==='HUMAN'&&bound(index.books,a.evidence)));
  const statements=index.rows.filter(r=>r.book===book).map(row=>{
    const normalized=amounts.filter(a=>a.evidence.line===row.line);
    const phrases=measurements(index,row);
    const owner=ch.decisions.find(d=>d.utterance_index===row.line);
    const views=ch.observations?.filter(o=>o.choice.line===row.line+1);
    return {
      ...(normalized.length?{normalized}:{}),
      ...(views?.length?{ownerViews:views}:{}),
      ...(leadIn(ch,row.line)?{preceding:cite(index.books,{book,line:row.line-1})}:{}),
      quote:cite(index.books,row), words:ch.quotes[row.line].words,
      lookup:row.terms.map(t=>({concept:t.key,role:t.role,origin:cite(index.books,row,t.from,t.to)})),
      stated:phrases.length===1?phrases[0]:null, owner:owner??null,
      ...(phrases.length>1?{multiple:phrases}:{}),
      ownerReplay:ch.replays.find(t=>t.line===row.line)??null,
      navigation:ch.navigation.items.filter(o=>o.event.line===row.line)
    };
  });
  const version=ch.observations?'transcript-extract-4':statements.some(s=>s.preceding)?'transcript-extract-3':statements.some(s=>s.multiple)?'transcript-extract-2':'transcript-extract-1';
  return {version, private:true, origin:ch.origin,
    warning:'Excerpt only. Times relative to the proxy in milliseconds. Unicode offsets, end exclusive. Search terms and nearby frames do not establish use. Missing amounts remain unknown.',
    statements};
}

type Amount = Extract<Answer,{kind:'owner'|'stated'}> | {kind:'normalized';value:Measurement} | {kind:'unknown';reason:string};
type Ingredient = {key:string;occurrences:Citation[];amount:Amount};
export type Guide = ReturnType<typeof recipe>;

// Keep every mention. One quoted phrase is never a sum, serving size or conversion.
function amount(index:Lookup,book:number,key:string,refs:Citation[],amounts:Measurement[]):Amount{
  const kind=index.books[book].origin.kind;
  if(kind==='DRAFT'||kind==='NOTES')return {kind:'unknown',reason:'No reviewed speech'};
  if(refs.length!==1)return {kind:'unknown',reason:'Multiple mentions'};
  const [ref]=refs;
  const exact=amounts.filter(({amount:a,evidence:q})=>a.ingredient===key&&q.line===ref.line&&q.from<=ref.from&&ref.to<=q.to);
  if(exact.length===1&&!index.books[book].decisions.some(d=>d.utterance_index===ref.line)){
    return {kind:'normalized',value:exact[0]};
  }
  const answer=ask(index,'How much '+key+'?',book);
  if(answer.kind==='stated'){
    const {measure,ingredientRef,context}=answer.value;
    insist(answer.value.ingredient===key&&[measure,ingredientRef,context].every(r=>
      r.book===book&&r.line===refs[0].line&&bound(index.books,r))&&
      ingredientRef.from===refs[0].from&&ingredientRef.to===refs[0].to);
    return answer;
  }
  if(answer.kind==='owner'){
    insist(bound(index.books,answer.evidence)&&answer.evidence.book===book&&answer.evidence.line===refs[0].line);
    return answer;
  }
  return {kind:'unknown',reason:'No single unambiguous amount'};
}

export function recipe(index:Lookup,book:number,amounts:Measurement[]=[]){
  const ch=index.books[book];
  insist(ch);
  const graph=network(index);
  const excerpt=extract(index,book,amounts);
  const groups=new Map<string,Citation[]>();
  for(const line of graph.lines){
    if(line.quote.book!==book)continue;
    for(const {node,span} of line.mentions){
      if(!node.startsWith('ingredient:'))continue;
      const key=node.slice('ingredient:'.length);
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key)?.push(span);
    }
  }
  const ingredients:Ingredient[]=Array.from(groups,([key,occurrences])=>({
    key,occurrences,amount:amount(index,book,key,occurrences,amounts)
  }));
  const actionWords=excerpt.statements.flatMap(s=>s.navigation.map(({event:e,scope})=>{
    const ref=cite(index.books,s.quote,e.begin,e.finish);
    insist(ref.text===e.term&&bound(index.books,ref)&&e.at_ms>=ref.start_ms&&e.at_ms<ref.end_ms);
    return {ref,scope,word:e.word,at_ms:e.at_ms};
  }));
  insist(actionWords.length===ch.navigation.items.length&&
    actionWords.every((a,i)=>a.word===ch.navigation.items[i].event.word));
  return {...excerpt,version:'recording-guide-1' as const,transcript:ch.speech,
    scope:'All lines in this excerpt, including commentary and cautions. Ingredient names are index terms only. A mention need not indicate use. No totals or missing steps inferred.',
    ingredients,actionWords};
}

export function amountLabel(a:Amount){
  if(a.kind==='normalized')return 'Stated · '+normalizedLabel(a.value);
  if(a.kind==='owner')return 'Owner · revision '+a.revision+' · '+a.measurement;
  if(a.kind==='stated')return 'Transcript · '+a.value.measure.text;
  return 'Amount not established';
}
