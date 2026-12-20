import {useMemo,useState} from 'react';
import {network,topicsFor,connections,exportNetwork,type Passage} from './network';
import {points,type Target} from './catalog';
import type {Lookup} from './retrieval';
import type {Role} from './topics';
import {time} from './frames';
import {download} from './Export';

const roles:Record<Role,string>={ingredient:'Ingredients',technique:'Techniques',sense:'Sensory cues'};
const groups=Object.entries(roles) as [Role,string][];

function Highlight({passage,node,near}:{passage:Passage;node:string;near:string}){
  const words=passage.mentions.filter(m=>m.node===node||m.node===near);
  const text=passage.quote.text;
  let end=0;
  return <>{words.map(({span})=>{
    const begin=end;
    end=span.to;
    return <span key={span.from}>{points(text,begin,span.from)}<mark>{span.text}</mark></span>;
  })}{points(text,end)}</>;
}

export function Connections({index,open}:{index:Lookup;open:(target:Target)=>void}){
  const graph=useMemo(()=>network(index),[index]);
  const [role,change]=useState<Role>('ingredient');
  const [input,search]=useState('');
  const [term,select]=useState('');
  const [near,refine]=useState('');
  const [scope,filter]=useState<number>();
  const [limit,show]=useState(8);
  const available=topicsFor(graph,role,input.trim(),scope);
  const active=available.find(t=>t.id===term)??available[0];
  const links=connections(graph,active?.id??'',scope);
  const other=graph.terms.filter(t=>links.others.has(t.id));
  const choice=other.find(t=>t.id===near);
  const matches=choice?links.others.get(choice.id)??[]:links.lines;
  function reset(){select('');refine('');show(8)}
  return <section className="compare connections" aria-label="Culinary connections">
    <h3>Follow a word through the kitchen</h3>
    <p className="sub">Choose a term, then narrow the list to words that occur nearby. The cook might be warning against a combination. Check the quote and recording.</p>
    <div className="wordScope">
      <label>Recording
        <select value={scope??''} onChange={e=>{reset();filter(e.target.value===''?undefined:Number(e.target.value));}}>
          <option value="">All recordings</option>
          {index.books.map((ch,i)=><option key={ch.speech} value={i}>{ch.origin.title}</option>)}
        </select>
      </label>
      <label>Filter terms
        <input type="search" placeholder="Try onion or प्याज" maxLength={80} value={input} onChange={e=>{reset();search(e.target.value);}}/>
      </label>
    </div>
    <div className="pills" role="group" aria-label="Type of term">
      {groups.map(([id,title])=><button key={id} aria-pressed={id===role} onClick={()=>{reset();search('');change(id)}}>{title}</button>)}
    </div>
    {active?<div className="comparison">
      <div>
        <label>Indexed term
          <select value={active.id} onChange={e=>{reset();select(e.target.value)}}>
            {available.map(t=><option key={t.id} value={t.id}>{t.key}</option>)}
          </select>
        </label>
        <p className="sub">Words in the same phrase</p>
        <div className="pills" role="group" aria-label="Narrow by nearby term">
          <button aria-pressed={!choice} onClick={()=>{refine('');show(8)}}>All mentions</button>
          {other.map(t=><button key={t.id} aria-pressed={choice?.id===t.id}
            onClick={()=>{refine(t.id);show(8)}}>{t.key} · {links.others.get(t.id)?.length}</button>)}
        </div>
        {!other.length&&<p>No other indexed terms in this phrase.</p>}
      </div>
      <div>
        <p role="status" className="eyebrow">{active.key}{choice?' · '+choice.key:''} · {matches.length} {matches.length===1?'line':'lines'}</p>
        {matches.slice(0,limit).map(p=>{
          const {quote:r}=p,ch=index.books[r.book];
          return <button className="quoteLink" key={r.book+'-'+r.line} onClick={()=>open(r)}>
            <b>{ch.origin.title} · {time(r.start_ms,true)} · {r.kind}</b>
            <span lang={ch.origin.language}>{p.prior?.text} <Highlight passage={p} node={active.id} near={choice?.id??''}/></span>
          </button>;
        })}
        {limit<matches.length&&<button className="outlined" onClick={()=>show(limit+8)}>Show more lines</button>}
      </div>
    </div>:<p role="status">No terms in this view. Try another category or clear the filter.</p>}
    <details><summary>Keep a copy of all connections</summary>
      <p>This private export contains full transcripts from every recording, with source times and credits. It excludes media and owner corrections.</p>
      <button className="outlined" onClick={()=>download(exportNetwork(index),'andaaz-connections.json')}>Save connections JSON</button>
    </details>
  </section>;
}
