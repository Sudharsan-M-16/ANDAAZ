import {cite,hex,insist,type Chapter,type Citation} from './catalog';
import {bindAmounts,type Measurement,type StatedAmount} from './amounts';

export const titles={
  DEICTIC_QUANTITY:'Unspecified amount',DEICTIC_STATE:'Visual cue',STATE:'Appearance',
  EXPLICIT_QUANTITY:'Stated amount',TIMING:'Timing',SOUND_SMELL:'Sound or scent'
};
export const explanations={
  NOT_STATED:'The phrase leaves the amount open.',
  ASR_UNCLEAR:'The words are uncertain. Check the recording.',
  NOT_VISIBLE:'No clear view was available.'
};
type Header={version:number;source:string;proxy:string;speech:string;run:string;omitted:number;rows:(string|null)[]};
type Position={id:string;at:number;quality:'OK'|'LOW'|'DARK'};
type Input={
  run:string;speech:string;id:string;category:keyof typeof titles;kind:'HUMAN'|'ASR';
  line:number;begin:number;end:number;shift:number;spans:string[];quote:string;
  start:number;stop:number;precision:'WORD'|'SEGMENT';support:'STATED'|'UNKNOWN';
  unknowns:(keyof typeof explanations)[];amount:StatedAmount|null;window:[number,number];frames:Position[];
};
export type Claim=Omit<Input,'amount'>&{evidence:Citation;amount?:Measurement};
export type Review={rows:(Claim|null)[];omitted:number};
const num=(v:number)=>Number.isSafeInteger(v)&&v>=0;
const sha=(v:unknown)=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v);
const pad=(i:number)=>String(i).padStart(2,'0');
function exact(value:unknown,keys:string){
  insist(value&&typeof value==='object'&&!Array.isArray(value));
  const allowed=keys.split(' ');
  insist(Object.keys(value).length===allowed.length&&allowed.every(k=>Object.hasOwn(value,k)));
}

export function checkProof(ch:Chapter,value:unknown):Header{
  exact(value,'version source proxy speech run omitted rows');
  const h=value as Header;
  insist(h.version===1&&ch.origin.offset_ms===0&&ch.origin.kind!=='NOTES');
  insist(h.source===ch.origin.source&&h.proxy===ch.origin.proxy&&h.speech===ch.speech&&num(h.omitted));
  insist(typeof h.run==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(h.run));
  insist(Array.isArray(h.rows)&&h.rows.length<=12&&h.rows.every(x=>x===null||sha(x)));
  insist(!h.omitted||h.rows.length===12);
  return h;
}

function source(ch:Chapter,r:Input){
  insist(num(r.line)&&r.line<ch.quotes.length&&num(r.shift)&&r.shift<=6000);
  insist(ch.origin.kind==='DRAFT'||r.shift===0);
  const q=ch.quotes[r.line];
  insist(num(r.start)&&num(r.stop)&&q.line.start_ms<=r.start&&r.start<r.stop&&r.stop<=q.line.end_ms);
  const evidence=cite([ch],{book:0,line:r.line},r.begin,r.end);
  insist(evidence.text===r.quote&&Array.isArray(r.spans)&&r.spans.length>0&&r.spans.length<=3000);
  let last=-1;
  for(const span of r.spans){
    const m=typeof span==='string'&&/^s([0-9]{4}):(0|[1-9][0-9]{0,3})-([1-9][0-9]{0,3})$/.exec(span);
    insist(m&&Number(m[1])===r.line+1);
    const begin=Number(m[2])-r.shift,end=Number(m[3])-r.shift;
    insist((last<0?begin===r.begin:begin>=last)&&begin<end&&end<=r.end);
    last=end;
  }
  insist(last===r.end);
  if(r.precision==='SEGMENT') insist(r.start===q.line.start_ms&&r.stop===q.line.end_ms);
  else {
    const words=q.words.filter(w=>w.begin<r.end&&w.finish>r.begin);
    insist(r.precision==='WORD'&&words.length&&words[0].at_ms===r.start&&words[words.length-1].end_ms===r.stop);
  }
  return evidence;
}

export function checkRow(ch:Chapter,h:Header,value:unknown,n:number):Claim{
  exact(value,'run speech id category spans line shift begin end quote kind start stop precision support unknowns amount window frames');
  const r=value as Input;
  insist(r.id==='c'+pad(n)&&r.run===h.run&&r.speech===h.speech&&r.speech===ch.speech);
  insist(r.kind===(ch.origin.kind==='HUMAN'?'HUMAN':'ASR'));
  insist(typeof r.category==='string'&&Object.hasOwn(titles,r.category));
  const evidence=source(ch,r);
  insist(Array.isArray(r.unknowns)&&r.unknowns.every(k=>typeof k==='string'&&Object.hasOwn(explanations,k)));
  insist(new Set(r.unknowns).size===r.unknowns.length);
  const vague=r.category==='DEICTIC_QUANTITY',weak=r.unknowns.includes('ASR_UNCLEAR');
  insist(r.unknowns.includes('NOT_STATED')===vague&&(!weak||r.kind==='ASR'));
  insist(r.support===(weak||vague?'UNKNOWN':'STATED'));
  const {amount,...rest}=r;
  let measured:Measurement|undefined;
  if(amount!==null){
    insist(r.kind==='HUMAN'&&r.support==='STATED'&&r.spans.includes(amount.source_span_id));
    const range=amount.source_span_id.split(':')[1].split('-').map(Number);
    const quote=cite([ch],{book:0,line:r.line},range[0],range[1]).text;
    measured=bindAmounts([ch],[[{amount,speech:r.speech,quote}]])[0][0];
  }
  insist(r.category!=='EXPLICIT_QUANTITY'||measured);
  insist(Array.isArray(r.window)&&r.window.length===2&&r.window.every(num));
  const [start,end]=r.window;
  insist(start<end&&end-start<=15000&&start<r.stop&&end>r.start&&end<=ch.origin.length_ms);
  insist(Array.isArray(r.frames)&&r.frames.length<=6);
  if(r.frames.length) insist(['STATE','DEICTIC_STATE','DEICTIC_QUANTITY'].includes(r.category));
  let prev=-1;
  r.frames.forEach((f,i)=>{
    exact(f,'id at quality');
    insist(f.id===r.id+'-f'+pad(i+1)&&num(f.at)&&f.at>prev&&f.at>=start&&f.at<=end&&f.at<ch.origin.length_ms);
    insist(['OK','LOW','DARK'].includes(f.quality));
    prev=f.at;
  });
  return {...rest,evidence,amount:measured};
}

type Bytes=Uint8Array<ArrayBuffer>;
const parse=(data:Bytes):unknown=>JSON.parse(new TextDecoder('utf8',{fatal:true}).decode(data));
export async function decodeReview(ch:Chapter,index:Bytes,seal:string|undefined,row:(n:number)=>Bytes):Promise<Review>{
  insist(index.length<=4096&&await hex(index)===seal);
  const h=checkProof(ch,parse(index));
  const rows=await Promise.all(h.rows.map(async(expected,i)=>{
    if(expected===null)return null;
    try {
      const data=row(i+1);
      insist(data.length<=262144&&await hex(data)===expected);
      return checkRow(ch,h,parse(data),i+1);
    } catch {
      // Keep the original numbering. This row has no authority over its neighbors.
      return null;
    }
  }));
  return {rows,omitted:h.omitted};
}

function block(id:string,max:number){
  const all=document.querySelectorAll('#'+id);
  const el=all[0],text=el?.textContent;
  insist(all.length===1&&el.tagName==='SCRIPT'&&text&&text.length<=4*Math.ceil(max/3));
  el.remove();
  return Uint8Array.from(atob(text),c=>c.charCodeAt(0));
}

export function readProof(root:HTMLElement,chapter:Chapter){
  return decodeReview(chapter,block('proof',4096),root.dataset.proof,n=>block('proof-'+n,262144));
}
