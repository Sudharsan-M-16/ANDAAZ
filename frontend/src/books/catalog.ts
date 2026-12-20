import type { Line } from '../lesson';
import {absence,details,type Observation} from './observations.ts';

export type Origin = {
  source: string; proxy: string; title: string; credit: string;
  length_ms: number; offset_ms: number; language: 'en'|'hi'|'ta'|'ta-en'|'und';
  kind: 'ASR'|'DRAFT'|'HUMAN'|'NOTES'; engine: string|null; revision: string;
};
export type Word = {begin: number; finish: number; at_ms: number; end_ms: number};
export type Quote = {line: Line; words: Word[]};
export type Gesture = Word & {term: string; line: number; word: number; qualified: boolean};
export type Operation = {
  event: Gesture;
  context_line?: number;
  scope: 'mention'|'non_use'|'qualified'|'completed';
  window: {word: number; start_ms: number; stop_ms: number; times: number[]; outside_line: number[]};
};
export type Decision = {
  cue: number; utterance_index: number; revision: number; checksum: string;
  amount: {value: string; unit: string; ingredient: string}|null;
};
export type Activity = {
  version:'image-change-1';
  pixels: [number,number,number,number,string,string][];
  positions: number[][];
  seal:string;
};
export type Chapter = {
  activity?: Activity;
  observations?: Observation[];
  origin: Origin; speech: string; quotes: Quote[]; decisions: Decision[];
  replays: {line:number;at_ms:number;revision:number;checksum:string}[];
  navigation: {version: string; binding: string; proxy_sha256: string; items: Operation[]; unindexed: number[]};
};
export type Shelf = {version: 'private-books-1'|'private-books-2'|'private-books-3'; chapters: Chapter[]};
export type Target = {book: number; line: number};
export type Citation = Target & {
  source: string; speech: string; proxy: string; from: number; to: number;
  start_ms: number; end_ms: number; kind: Origin['kind']; text: string;
};

// Keep a split qualifier attached even when the learner entered via search, not a marker.
export function leadIn(ch:Chapter,line:number) {
  const prior=ch.quotes[line-1]?.line, current=ch.quotes[line]?.line;
  if(!prior||!current) return undefined;
  if(ch.navigation.items.some(item=>item.event.line===line&&item.context_line===line-1))return prior;
  if(current.start_ms-prior.end_ms<=500&&
    /\b(?:never|not|avoid|skip|no need to|(?:do not|don['’]t)(?: need to| have to)?)\s*$/iu.test(prior.text)) return prior;
  return undefined;
}

export function insist(ok: unknown): asserts ok {
  if (!ok) throw Error('Unverified library evidence');
}
export function points(text: string, start: number, stop?: number) {
  return Array.from(text).slice(start,stop).join('');
}
export function cite(books: Chapter[], target: Target, from=0, to?: number): Citation {
  const {book,line}=target, {origin,quotes,speech}=books[book];
  const u=quotes[line].line, end=to??Array.from(u.text).length;
  insist(int(from) && int(end) && from<end && end<=Array.from(u.text).length);
  return { book,line,source:origin.source,proxy:origin.proxy,speech,kind:origin.kind,
    from,to:end,text:points(u.text,from,end),start_ms:u.start_ms,end_ms:u.end_ms };
}
export function bound(books: Chapter[], ref: Citation) {
  if (!books[ref.book]?.quotes[ref.line] || !int(ref.book) || !int(ref.line)) return false;
  try {
    const actual=cite(books,ref,ref.from,ref.to);
    return (Object.keys(actual) as (keyof Citation)[]).every(k=>ref[k]===actual[k]);
  } catch { return false; }
}
const sha=(s: string)=>typeof s==='string' && /^[a-f0-9]{64}$/.test(s);
const int=(v: number)=>Number.isSafeInteger(v)&&v>=0;
const valid=(v: string,n=1024)=>typeof v==='string'&&!!v.trim()&&Array.from(v).length<=n;
export async function hex(bytes: Uint8Array<ArrayBuffer>) {
  const digest = await crypto.subtle.digest('SHA-256',bytes);
  return Array.from(new Uint8Array(digest), b=>b.toString(16).padStart(2,'0')).join('');
}
export async function fingerprint(...objects: unknown[]) {
  const json=JSON.stringify(objects,(_,item)=>item&&typeof item==='object'&&!Array.isArray(item)
    ? Object.fromEntries(Object.keys(item).sort().map(k=>[k,item[k]])) : item);
  return hex(new TextEncoder().encode(json.replace(/[\u007f-\uffff]/g,c=>
    '\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'))));
}

export async function validateCatalog(value: unknown): Promise<Shelf> {
  const s=value as Shelf;
  insist(Array.isArray(s?.chapters) && s.chapters.length>0 && s.chapters.length<=8);
  const format=s.chapters.some(ch=>ch.observations!==undefined)?'private-books-3':
    s.chapters.some(ch=>ch.activity!==undefined)?'private-books-2':'private-books-1';
  insist(s.version===format);
  const source=new Set<string>(), proxy=new Set<string>();
  for (const ch of s.chapters) {
    const {origin:o,quotes,navigation:nav,decisions}=ch;
    insist(sha(o.source) && sha(o.proxy) && !source.has(o.source) && !proxy.has(o.proxy));
    source.add(o.source); proxy.add(o.proxy);
    insist(valid(o.title)&&valid(o.credit)&&int(o.length_ms)&&o.length_ms>=30000&&o.length_ms<=180000&&
      int(o.offset_ms)&&['en','ta','hi','ta-en','und'].includes(o.language)&&
      (o.kind==='HUMAN'||o.kind==='NOTES'?o.engine===null:(o.kind==='ASR'||o.kind==='DRAFT')&&valid(o.engine??''))&&
      typeof o.revision==='string'&&/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(o.revision));
    insist(Array.isArray(quotes)&&quotes.length>=1&&quotes.length<=200);
    insist(await fingerprint(o,quotes)===ch.speech);
    let end=0;
    for (const {line:u,words} of quotes) {
      insist(valid(u.text,500)&&int(u.start_ms)&&int(u.end_ms)&&end<=u.start_ms&&
        u.start_ms<u.end_ms&&u.end_ms<=o.length_ms&&Array.isArray(words)&&words.length<=500);
      end=u.end_ms;
      let at=u.start_ms,off=0;
      const size=Array.from(u.text).length;
      for (const w of words) {
        insist([w.begin,w.finish,w.at_ms,w.end_ms].every(int)&&off<=w.begin&&w.begin<w.finish&&
          w.finish<=size&&points(u.text,w.begin,w.finish).trim()&&at<=w.at_ms&&
          w.at_ms<w.end_ms&&w.end_ms<=end);
        at=w.end_ms; off=w.finish;
      }
    }
    insist(['operations-1','operations-2','operations-3'].includes(nav.version)&&sha(nav.binding)&&nav.proxy_sha256===o.proxy&&
      Array.isArray(nav.items)&&nav.items.length<=3600&&Array.isArray(nav.unindexed)&&
      nav.unindexed.every(n=>int(n)&&n<quotes.length));
    insist((nav.version==='operations-3')===nav.items.some(i=>i.context_line!==undefined));
    let prev=-1, prevEnd=0;
    for (const {event:e,window:w,scope,context_line:prior} of nav.items) {
      const q=quotes[e.line];
      insist([e.word,e.at_ms,e.end_ms,e.line,e.begin,e.finish,w.start_ms,w.stop_ms].every(int)&&
        q&&valid(e.term,80)&&typeof e.qualified==='boolean'&&
        ['mention','non_use','qualified','completed'].includes(scope)&&!(scope==='mention'&&e.qualified)&&
        e.word>prev && e.word===w.word && prevEnd<=e.at_ms && e.finish>e.begin &&
        points(q.line.text,e.begin,e.finish)===e.term && q.words.some(word=>
          word.begin<=e.begin&&word.finish>=e.finish&&e.at_ms===word.at_ms&&e.end_ms===word.end_ms));
      if(prior!==undefined){
        insist(int(prior)&&e.qualified&&(scope==='qualified'||scope==='non_use')&&
          (prior===e.line||prior===e.line-1));
        if(prior!==e.line){
          const priorQuote=quotes[prior], last=priorQuote.words.at(-1);
          insist(last&&e.begin===0&&e.at_ms-last.end_ms>=0&&e.at_ms-last.end_ms<=500&&
            !/[.!?;:]\s*$/u.test(priorQuote.line.text));
          if(scope==='non_use') insist(e.term.toLowerCase()==='use'&&
            /\b(?:never|avoid|skip|not|no need to|(?:do not|don['’]t)(?: need to| have to)?)\s*$/iu.test(priorQuote.line.text));
        }
      }
      prev=e.word; prevEnd=e.end_ms;
      insist(w.start_ms<=e.at_ms && e.at_ms<w.stop_ms && w.stop_ms<=o.length_ms &&
        w.stop_ms-w.start_ms<=12000 && Array.isArray(w.times) && w.times.length<=6 &&
        w.times.every((t,i)=>int(t)&&t%125===0&&w.start_ms<=t&&t<w.stop_ms&&(!i||w.times[i-1]<t))&&
        JSON.stringify(w.outside_line)===JSON.stringify(w.times.filter(t=>t<q.line.start_ms||t>=q.line.end_ms)));
    }
    if(ch.activity!==undefined) await checkActivity(ch,ch.activity);
    insist(Array.isArray(ch.replays)&&ch.replays.length<=quotes.length);
    const links=new Set<number>();
    for(const point of ch.replays){
      insist(int(point.line)&&point.line<quotes.length&&!links.has(point.line)&&
        int(point.at_ms)&&point.at_ms%125===0&&point.at_ms<o.length_ms&&sha(point.checksum)&&
        int(point.revision)&&point.revision>0&&point.revision<=256);
      links.add(point.line);
    }
    if(ch.observations!==undefined) await checkObservations(ch,ch.observations);
    insist(Array.isArray(decisions)&&decisions.length<=9&&(o.kind==='ASR'||!decisions.length));
    const reviewed=new Set<number>();
    for (const d of decisions) {
      const n=d.utterance_index,a=d.amount;
      insist(int(n)&&n<quotes.length&&!reviewed.has(n)&&sha(d.checksum)&&int(d.revision)&&
        d.revision>=1&&d.revision<=1000&&int(d.cue)&&d.cue>=1&&d.cue<=9);
      reviewed.add(n);
      if (a!==null) insist(valid(a.value,13)&&/^(?:[1-9]\d{0,5}|0)(?:\.\d{1,6})?$/.test(a.value)&&
        Number(a.value)>0&&valid(a.ingredient,64)&&/^[a-z]+(?: [a-z]+){0,4}$/i.test(a.ingredient)&&
        ['cup','tablespoon','teaspoon','spoon','gram','kg','ml','litre','piece','pinch'].includes(a.unit)&&
        new RegExp('\\b'+a.ingredient+'\\b','i').test(quotes[n].line.text));
    }
  }
  return s;
}

async function checkObservations(ch:Chapter, notes:Observation[]){
  insist(Array.isArray(notes)&&notes.length>0&&notes.length<=256);
  const revisions=new Set(ch.replays.map(r=>r.revision)), seen=new Set<number>();
  for(const row of notes){
    const {choice:c,revision,checksum,seal}=row;
    insist(int(revision)&&revision>=1&&revision<=256&&!revisions.has(revision)&&sha(checksum)&&
      sha(seal)&&Object.keys(row).length===4&&c?.operation==='OBSERVE'&&Object.keys(c).length===6&&
      int(c.line)&&int(c.word)&&!seen.has(c.word)&&sha(c.subject)&&Array.isArray(c.frames)&&
      (c.missing===null?c.frames.length>=2&&c.frames.length<=3:
        typeof c.missing==='string'&&Object.hasOwn(absence,c.missing)&&c.frames.length===0));
    const item=ch.navigation.items.find(x=>x.event.word===c.word);
    insist(item&&item.event.line+1===c.line&&c.frames.every((f,i)=>
      int(f.at_ms)&&(!i||c.frames[i-1].at_ms<f.at_ms)&&item.window.times.includes(f.at_ms)&&
      Object.keys(f).length===2&&typeof f.detail==='string'&&Object.hasOwn(details,f.detail)));
    insist(c.subject===await fingerprint('owner-views-1',ch.origin.proxy,ch.speech,item)&&
      seal===await fingerprint('owner-pairing-1',c,revision,checksum));
    revisions.add(revision);seen.add(c.word);
  }
}

async function checkActivity({origin:o,speech,navigation:nav}:Chapter,a:Activity){
  insist(a?.version==='image-change-1'&&Array.isArray(a.pixels)&&
    a.pixels.length===Math.ceil(o.length_ms/125)&&Array.isArray(a.positions)&&
    a.positions.length===nav.items.length&&a.positions.length>0&&sha(a.seal));
  for(const [i,row] of a.pixels.entries()){
    insist(Array.isArray(row)&&row.length===6);
    const [light,detail,difference,share,signature,checksum]=row;
    insist([light,detail,difference,share].every(int)&&light<=255&&detail<=1020**2&&
      difference<=255000&&share<=1000&&(i>0||(!difference&&!share))&&
      typeof signature==='string'&&/^[a-f0-9]{16}$/.test(signature)&&sha(checksum));
  }
  for(const [n,points] of a.positions.entries()){
    const w=nav.items[n].window;
    insist(Array.isArray(points)&&points.length===w.times.length&&points.every((t,i)=>
      int(t)&&t%125===0&&t>=w.start_ms&&t<w.stop_ms&&(!i||points[i-1]<t)&&
      w.times.reduce((left,next)=>Math.abs(next-t)<Math.abs(left-t)?next:left)===w.times[i]));
  }
  insist(a.seal===await fingerprint(a.version,o.proxy,speech,nav.binding,a.pixels,a.positions));
}

function unpack(id: string,max: number) {
  const element=document.getElementById(id), text=element?.textContent;
  insist(element&&text&&text.length<=Math.ceil(max/3)*4&&text.length%4===0);
  element.remove();
  const data=atob(text);
  insist(data.length<=max);
  const bytes=new Uint8Array(data.length);
  for(let i=0;i<data.length;i++) bytes[i]=data.charCodeAt(i);
  return bytes;
}

export async function openLibrary(root: HTMLElement) {
  const payload=unpack('books',8000000);
  insist(await hex(payload)===root.dataset.seal);
  const shelf=await validateCatalog(JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(payload)));
  let remaining=120000000;
  const movies: Blob[]=[];
  for(const [i,ch] of shelf.chapters.entries()){
    const bytes=unpack('film-'+i,Math.min(remaining,100000000));
    remaining-=bytes.length;
    insist(await hex(bytes)===ch.origin.proxy);
    movies.push(new Blob([bytes],{type:'video/webm'}));
  }
  return {shelf,urls:movies.map(blob=>URL.createObjectURL(blob))};
}
