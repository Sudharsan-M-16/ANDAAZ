import {cite,hex,insist,type Chapter,type Citation} from './catalog.ts';

export type StatedAmount = {
  ingredient:string; value:string; unit:string; unit_status:'KNOWN';
  source_span_id:string; source_type:'STATED'; correction_id:null;
};
export type Measurement = {amount:StatedAmount; evidence:Citation};

const units=new Set(['spoon','teaspoon','tablespoon','cup','glass','bowl','gram','kg','ml','litre']);

// Preserve each lexical unit. A spoon does not identify a teaspoon or tablespoon.
export function normalizedLabel({amount:a}:Measurement){
  const suffix=a.value==='1'||['kg','ml'].includes(a.unit)?'':a.unit==='glass'?'es':'s';
  return a.value+' '+a.unit+suffix+' · '+a.ingredient;
}

export function bindAmounts(books:Chapter[],value:unknown):Measurement[][]{
  insist(Array.isArray(value)&&value.length===books.length);
  return books.map((chapter,book)=>{
    const entries:unknown=value[book];
    insist(Array.isArray(entries)&&entries.length<=12);
    if(entries.length) insist(chapter.origin.kind==='HUMAN');
    let last=-1,end=0;
    return entries.map((entry:{speech:string;quote:string;amount:StatedAmount})=>{
      const a=entry?.amount;
      insist(entry.speech===chapter.speech&&Object.keys(entry).length===3&&a&&Object.keys(a).length===7);
      insist(a.source_type==='STATED'&&a.correction_id===null&&a.unit_status==='KNOWN'&&units.has(a.unit));
      insist(typeof a.value==='string'&&/^(?:0|[1-9][0-9]{0,5})(?:\.[0-9]{0,5}[1-9])?$/.test(a.value)&&a.value!=='0');
      insist(typeof a.ingredient==='string'&&/^[a-z]{1,40}$/.test(a.ingredient));
      const m=typeof a.source_span_id==='string'&&/^s([0-9]{4}):(0|[1-9][0-9]{0,3})-([1-9][0-9]{0,3})$/.exec(a.source_span_id);
      insist(m);
      const line=Number(m[1])-1,from=Number(m[2]),to=Number(m[3]);
      insist(line>=0&&line<chapter.quotes.length&&(line>last||(line===last&&from>=end)));
      last=line;end=to;
      const evidence=cite(books,{book,line},from,to);
      insist(evidence.text===entry.quote);
      return {amount:a,evidence};
    });
  });
}

export async function readAmounts(root:HTMLElement,books:Chapter[]){
  const element=document.getElementById('amounts'),encoded=element?.textContent;
  insist(element&&encoded&&encoded.length<=Math.ceil(8000000/3)*4);
  element.remove();
  const bytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
  insist(bytes.length<=8000000&&await hex(bytes)===root.dataset.amounts);
  return bindAmounts(books,JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes)));
}
