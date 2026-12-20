import { bound, cite, leadIn, points, type Chapter, type Citation, type Target } from './catalog.ts';
import { named, norm, tags, type Role, type Tag } from './topics.ts';

import {measurements,unsafe,type Stated} from './measurements.ts';
export {stated} from './measurements.ts';

export type Row = Target & { text:string; terms:Tag[]; literal:string };
type Relation = {ingredient:string; technique:string; witnesses:Target[]};
export type Lookup = {books:Chapter[]; rows:Row[]; relationships:Relation[]};

export function indexBooks(books:Chapter[]):Lookup {
  const rows:Row[]=[], graph=new Map<string,Relation>();
  books.forEach((ch,book)=>ch.quotes.forEach(({line:{text}},line)=>{
    const terms=tags(text);
    rows.push({book,line,text,terms,literal:norm(text)});
    // Co-mention only. Keep every edge tied to the whole utterance including negations.
    const roleKeys=(role:Role)=>new Set(terms.filter(t=>t.role===role).map(t=>t.key));
    const methods=roleKeys('technique');
    for(const ingredient of roleKeys('ingredient')) for(const technique of methods){
      const edge=ingredient+'|'+technique;
      const relation=graph.get(edge)??{ingredient,technique,witnesses:[]};
      relation.witnesses.push({book,line});
      graph.set(edge,relation);
    }
  }));
  return {books,rows,relationships:Array.from(graph.values())};
}

function wholeTerm(text:string,query:string) {
  // Use Unicode marks as part of the token, including Indic vowel signs.
  const inner=/[\p{L}\p{M}\p{N}_]/u;
  for(let at=text.indexOf(query); at!==-1; at=text.indexOf(query,at+1)){
    const before=Array.from(text.slice(0,at)).at(-1)??'';
    const after=Array.from(text.slice(at+query.length))[0]??'';
    if(!inner.test(before)&&!inner.test(after)) return true;
  }
  return false;
}

export function lookup(index:Lookup,input:string,book?:number,literalOnly=false) {
  if(input.length>128) return [];
  const query=norm(input.trim());
  if(!query) return [];
  const keys=literalOnly?[]:queryKeys(query);
  const exact:Row[]=[],related:Row[]=[];
  for(const row of index.rows){
    if(book!==undefined&&row.book!==book) continue;
    if(literalOnly?row.literal.includes(query):wholeTerm(row.literal,query)) exact.push(row);
    else if(keys.length&&keys.every(key=>row.terms.some(t=>t.key===key))) related.push(row);
  }
  return [...exact,...related];
}

// Unknown words must not vanish from a query ("not fried", "salt substitute", ...).
function queryKeys(query:string){
  let from=0;
  const keys:string[]=[];
  for(const t of tags(query)){
    if(!/^\s*$/u.test(points(query,from,t.from))) return [];
    keys.push(t.key);
    from=t.to;
  }
  return points(query,from).trim()?[]:keys;
}

export function topics(index:Lookup,book:number,role:Role){
  return [...new Set(index.rows.flatMap(row=>row.book===book
    ?row.terms.filter(t=>t.role===role).map(t=>t.key):[]))].sort();
}

type Intent={mode:'location'|'amount'; keys:string[]};
export type Answer =
  | {kind:'unknown'; reason:string; related?:Citation[]}
  | {kind:'location'; evidence:Citation; preceding?:Citation}
  | {kind:'views'; evidence:Citation; preceding?:Citation; action:number; revision:number; checksum:string; focus:number}
  | {kind:'stated'; value:Stated}
  | {kind:'owner'; evidence:Citation; ingredient:string; measurement:string; revision:number; checksum:string};

function parse(input:string):Intent|null {
  if(input.length>140||unsafe.test(input)) return null;
  const q=norm(input.trim()).replace(/[?？]$/u,'').trim();
  const amount=/^(?:how much(?: of)?|amount of|kitna|kitni|कितना|कितनी|எவ்வளவு|evlo) (?:the )?(.+?)(?: is (?:used|mentioned))?$/u.exec(q)
    ??/^(.+?) (?:எவ்வளவு|evvalavu|evlo|कितना|कितनी|kitna|kitni)$/u.exec(q);
  if(amount){
    const t=named(amount[1]);
    return t?.role==='ingredient'?{mode:'amount',keys:[t.key]}:null;
  }
  const locate=/^where (?:is|are) (?:the )?(.+) mentioned$/u.exec(q)
    ??/^(?:find|show|locate|where is|when does it|when do i|when to|எங்கே|कहाँ|कहां|enga|kahaan) (?:the )?(.+)$/u.exec(q)
    ??/^(.+?) (?:எங்கே|कहाँ|कहां|enga|kahaan)$/u.exec(q);
  if(!locate) return null;
  const keys=queryKeys(locate[1].replace(/\s+the\s+/gu,' '));
  if(!keys.length||keys.length>2) return null;
  return {mode:'location',keys};
}

const unknown=(reason='This recording does not establish that.'):Answer=>({kind:'unknown',reason});
export function ask(index:Lookup,input:string,book:number):Answer{
  const ch=index.books[book];
  const match=input.length<=140&&/^what can i see (?:at|for) action ([1-9]\d{0,3})\??$/iu.exec(input.trim());
  if(ch&&match&&ch.origin.kind!=='NOTES'){
    const action=Number(match[1])-1;
    const op=ch.navigation.items[action];
    const note=ch.observations?.find(n=>n.choice.word===op?.event.word);
    if(!op||!note||note.choice.missing||note.choice.frames[1]?.detail==='unknown')
      return unknown('No focused detail was established by the owner for that action.');
    const line=op.event.line;
    const evidence=cite(index.books,{book,line});
    const preceding=leadIn(ch,line)?cite(index.books,{book,line:line-1}):undefined;
    if(unsafe.test(evidence.text)||!bound(index.books,evidence)||
      (preceding&&(unsafe.test(preceding.text)||!bound(index.books,preceding))))return unknown();
    return {kind:'views',evidence,preceding,action,revision:note.revision,
      checksum:note.checksum,focus:note.choice.frames[1].at_ms};
  }
  const intent=parse(input);
  if(index.books[book]?.origin.kind==='NOTES')
    return unknown('These are owner notes. No spoken answer is established.');
  if(!intent||!index.books[book]) return unknown('Not established. Ask where a term is mentioned or how much of one ingredient was stated.');
  const mentions=index.rows.filter(r=>r.book===book&&
    intent.keys.every(k=>r.terms.some(t=>t.key===k)));
  const rows=mentions.filter(r=>!unsafe.test(r.text));
  if(!rows.length) return unknown();
  if(intent.mode==='location'){
    const evidence=cite(index.books,rows[0]);
    if(!bound(index.books,evidence)) return unknown();
    if(!leadIn(index.books[book],evidence.line))return {kind:'location',evidence};
    const preceding=cite(index.books,{book,line:evidence.line-1});
    return !unsafe.test(preceding.text)&&bound(index.books,preceding)
      ?{kind:'location',evidence,preceding}:unknown();
  }
  if(index.books[book].origin.kind==='DRAFT') return unknown('Unreviewed speech. Check the audio with the speaker.');
  const ingredient=intent.keys[0];
  // A measured line is not a recipe total. With multiple mentions, leave attribution to review.
  if(mentions.length!==rows.length)return unknown();
  const unresolved=(reason:string):Answer=>({kind:'unknown',reason,
    related:rows.slice(0,6).map(r=>cite(index.books,r)).filter(r=>bound(index.books,r))});
  if(rows.length!==1) return unresolved('Several lines mention it. A single amount is not established.');
  const row=rows[0];
  const decision=index.books[book].decisions.find(d=>d.utterance_index===row.line&&d.amount&&
    named(d.amount.ingredient)?.key===ingredient);
  const value=measurements(index,row).find(q=>q.ingredient===ingredient);
  if(value && !decision && [value.measure,value.ingredientRef,value.context].every(c=>bound(index.books,c)))
    return {kind:'stated',value};
  if(decision?.amount&&!value) {
    const a=decision.amount;
    return {kind:'owner',evidence:cite(index.books,row),ingredient:a.ingredient,
      measurement:a.value+' '+a.unit,revision:decision.revision,checksum:decision.checksum};
  }
  return unresolved('No single unambiguous amount is established for that ingredient.');
}
