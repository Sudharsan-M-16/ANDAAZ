import {useMemo,useState} from 'react';
import {Icon} from '../Icons';
import {Related} from './Related';
import {Connections} from './Connections';
import {network,sharedPhrases} from './network';
import {time} from './frames';
import {lookup,topics,type Lookup} from './retrieval';
import {leadIn,type Chapter,type Target} from './catalog';

type Browse={index:Lookup; open:(target:Target)=>void};

function Compare({index,open}:Browse){
  const paired=useMemo(()=>sharedPhrases(network(index)),[index]);
  const [broad,widen]=useState(false);
  const [pair,setPair]=useState([0,1]);
  const [filter,setFilter]=useState('');
  const common=pair.map(n=>new Set([...topics(index,n,'ingredient'),...topics(index,n,'technique')]));
  const shared=[...common[0]].filter(k=>common[1].has(k));
  return <section aria-label="Compare recordings" className="compare">
    <h3>Compare two recordings</h3>
    <p className="sub">Connections show {broad?'terms anywhere on the same line, even in different clauses':'terms in the same short phrase'}. A mention can include advice to leave something out.</p>
    <button className="outlined" aria-pressed={broad} onClick={()=>widen(!broad)}>Include whole-line connections</button>
    <div className="pills">
      <button aria-pressed={!filter} onClick={()=>setFilter('')}>All connections</button>
      {shared.map(k=><button key={k} aria-pressed={filter===k} onClick={()=>setFilter(k)}>{k}</button>)}
    </div>
    {!shared.length&&<p>No shared indexed terms.</p>}
    <div className="comparison">
      {pair.map((id,side)=>{
        const links=(broad?index.relationships:paired).filter(edge=>(!filter||filter===edge.ingredient||filter===edge.technique)&&
          edge.witnesses.some(w=>w.book===id));
        const target=filter?index.rows.find(r=>r.book===id&&r.terms.some(t=>t.key===filter)):undefined;
        return <div key={side}>
          <label><span className="eyebrow">Recording {side+1}</span>
          <select value={id} onChange={event=>{
            setFilter('');setPair(pair.map((n,i)=>i===side?Number(event.target.value):n));
          }}>{index.books.map(({origin:o},i)=>
            <option key={o.source} value={i} disabled={i===pair[1-side]}>{o.title}</option>)}</select></label>
          {target&&<button className="quoteLink" onClick={()=>open(target)}>
            <b>{time(index.books[id].quotes[target.line].line.start_ms)}</b>{leadIn(index.books[id],target.line)?.text} {target.text}
          </button>}
          <div className="edges">{links.map(link=><div className="edge" key={link.ingredient+'-'+link.technique}>
            <span>{link.ingredient} <Icon name="link" size={14}/> {link.technique}</span>
            {link.witnesses.filter(w=>w.book===id).map(w=><button key={w.line}
              aria-label={link.ingredient+' with '+link.technique+', line '+(w.line+1)}
              onClick={()=>open(w)}>{time(index.books[id].quotes[w.line].line.start_ms,true)}</button>)}
          </div>)}</div>
          {!links.length&&<p className="sub">No paired mentions here.</p>}
        </div>;
      })}
    </div>
  </section>;
}

export function Results({query,index,open,book}:{query:string;book?:number}&Browse){
  if(book===undefined&&query.startsWith('@'))return <Related key={query} code={query} index={index} open={open}/>;
  const rows=lookup(index,query,book);
  return <div className="results">
    <p role="status" className="eyebrow">{rows.length?rows.length+(rows.length===1?' matching line':' matching lines'):'No matches. Try a single word from the recording.'}</p>
    {rows.map(r=>{
      const ch=index.books[r.book];
      return <button className="quoteLink" key={r.book+'-'+r.line} onClick={()=>open(r)}>
        <b>{ch.origin.title} · {time(ch.quotes[r.line].line.start_ms,true)}</b>
        <span lang={ch.origin.language}>{leadIn(ch,r.line)?.text} {r.text}</span></button>;
    })}
  </div>;
}

export function Cover({src,ch}:{src:string;ch:Chapter}){
  const start=ch.navigation.items[0]?.event.at_ms??ch.quotes[0].line.start_ms;
  return <video muted aria-hidden="true" tabIndex={-1} preload="metadata" playsInline
    src={src+'#t='+Math.min(ch.origin.length_ms-125,Math.max(125,start))/1000}/>;
}

export function Collection({index,open,urls}:{urls:string[]}&Browse){
  const [q,setQ]=useState('');
  const [view,choose]=useState<'shelf'|'compare'|'terms'>('shelf');
  const compare=view==='compare';
  return <div className="collection">
    <div className="welcome">
      <div><p className="eyebrow">The kitchen archive</p>
        <h2>Learn the moment.</h2>
        <p>Return to the cook’s words and see what was happening in the pan.</p></div>
      <div>
        <label className="search"><Icon name="search"/><input type="search" value={q} onChange={e=>setQ(e.target.value)}
          maxLength={128} aria-label="Search across recordings" placeholder="Search ingredients or techniques"/></label>
        <p className="sub">Try “brinjal” or “poondu”. Selected Tamil and Hindi terms work too.</p>
        <details className="sub"><summary>Explore related speech</summary><p>For multilingual phrases run <code>make related-collection</code> on the owner machine. Paste the private @ code into the search box. Each result opens the quoted line.</p></details>
      </div>
    </div>
    {q.trim()?<Results query={q} index={index} open={open}/>:<>
    <div className="shelfHeading">
      <h3>Recordings <small>({index.books.length})</small></h3>
      <div className="split">
        <button className="outlined" aria-expanded={view==='terms'} onClick={()=>choose(view==='terms'?'shelf':'terms')}>
          <Icon name="link"/>{view==='terms'?'Back to recordings':'Explore connections'}</button>
        {index.books.length>1&&<button className="outlined" aria-expanded={compare} onClick={()=>choose(compare?'shelf':'compare')}>
          <Icon name="source"/>{compare?'Back to recordings':'Compare recipes'}</button>}
      </div>
    </div>
    {view==='terms'?<Connections index={index} open={open}/>:compare?<Compare index={index} open={open}/>:<div className="covers">
      {index.books.map((ch,i)=><article key={ch.origin.source}>
        <button className="cover" onClick={()=>open({book:i,line:0})}>
          <span className="coverImage"><Cover src={urls[i]} ch={ch}/><b>{time(ch.origin.length_ms)}</b></span>
          <span className="kicker">{ch.origin.language.toUpperCase()} · {ch.origin.kind==='ASR'?'Machine transcript':ch.origin.kind==='DRAFT'?'Unreviewed ASR draft':ch.origin.kind==='NOTES'?'Owner notes':'Human transcript'}</span>
          <span className="dish">{ch.origin.title} <Icon name="forward"/></span>
          <span className="sub">{ch.quotes.length} timed lines · {ch.navigation.items.length} action mentions</span>
        </button>
        <details><summary>Source &amp; credit</summary><p>{ch.origin.credit}</p></details>
      </article>)}
    </div>}</>}
  </div>;
}
