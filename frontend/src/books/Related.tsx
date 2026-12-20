import {useEffect,useState} from 'react';
import {bound,cite,fingerprint,insist,leadIn,type Citation,type Target} from './catalog';
import {time} from './frames';
import type {Lookup} from './retrieval';

export async function locations(index:Lookup,code:string):Promise<Citation[]>{
  insist(/^@[a-f0-9]{64}(?:\.(?:0|[1-9]\d{0,3})){1,5}$/.test(code));
  const [seal,...items]=code.slice(1).split('.');
  const ids=items.map(Number);
  insist(new Set(ids).size===ids.length);
  insist(seal===await fingerprint('related-1',index.books.map(b=>b.speech),ids));
  return ids.map(id=>{
    const row=index.rows[id];
    insist(row);
    const ref=cite(index.books,row);
    insist(bound(index.books,ref)&&ref.text===row.text);
    return ref;
  });
}

export function Related({index,code,open}:{index:Lookup;code:string;open:(target:Target)=>void}){
  const [rows,setRows]=useState<Citation[]|null>();
  useEffect(()=>{
    let active=true;
    void locations(index,code).then(result=>{if(active)setRows(result)})
      .catch(()=>{if(active)setRows(null)});
    return ()=>{active=false};
  },[code,index]);
  if(!rows)return <p role="status">{rows===null?'This code does not match this library. Check the recording order and transcript revision.':'Checking source locations…'}</p>;
  return <section aria-label="Related lines" className="results">
    <p className="eyebrow" role="status">Explore {rows.length} possible {rows.length===1?'match':'matches'}</p>
    <p>Similarity can return unrelated passages even for an absent ingredient. Check the original context before relying on a match.</p>
    {rows.map(r=>{
      const ch=index.books[r.book];
      return <button className="quoteLink" key={r.book+'-'+r.line} onClick={()=>open(r)}>
        <b>{ch.origin.title} · {time(r.start_ms,true)} · {r.kind==='NOTES'?'Owner notes':r.kind==='ASR'?'Machine transcript':r.kind==='DRAFT'?'Unreviewed draft':'Human transcript'}</b>
        <span lang={ch.origin.language}>{leadIn(ch,r.line)?.text} {r.text}</span>
      </button>;
    })}
  </section>;
}
