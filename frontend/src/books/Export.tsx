import {normalizedLabel} from './amounts';
import {amountLabel,type Guide} from './recipe';
import {time} from './frames';
import {absence,order} from './observations';
export {extract} from './recipe';

export function download(value:unknown,name:string){
  const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)+'\n'],{type:'application/json'}));
  const link=document.createElement('a');link.href=url;link.download=name;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}

export function Paper({guide}:{guide:Guide}){
  const {origin,statements,ingredients}=guide;
  return <article className="paper">
    <h2>{origin.title}</h2>
    <p>Private excerpt · {origin.kind} · {origin.language} · {time(origin.length_ms)}</p>
    <p>{origin.credit}</p>
    <p>Each time refers to the normalized recording. Unlisted amounts are not established. Check the original before relying on a transcript.</p>
    <h3>Ingredients mentioned</h3>
    <p>Some mentions describe ingredients to skip. See each numbered line for context. Amounts apply only to the cited words.</p>
    {ingredients.length?<ul>{ingredients.map(g=><li key={g.key}>
      <strong>{g.key}</strong> · {amountLabel(g.amount)} · {g.occurrences.map(r=>r.line+1).join(', ')}
    </li>)}</ul>:<p>No indexed ingredients in this excerpt.</p>}
    <h3>Recording in order</h3>
    {statements.map(({quote:q,stated:s,multiple,normalized,owner,ownerReplay,ownerViews})=><section key={q.line}>
      <h3>{q.line+1} · {time(q.start_ms,true)} – {time(q.end_ms,true)}</h3>
      <p lang={origin.language}>{q.text}</p>
      {ownerViews?.map(({choice:c,revision,checksum})=><p key={checksum}>Owner observation · revision {revision} · {c.missing?
        absence[c.missing]:c.frames.map((f,i)=>order[i]+' '+time(f.at_ms,true)).join(' · ')}</p>)}
      {ownerReplay&&<p>Owner replay · revision {ownerReplay.revision} · {time(ownerReplay.at_ms,true)}</p>}
      {normalized?.map(m=><p className="sourced" key={m.amount.source_span_id}>Stated · {normalizedLabel(m)}</p>)}
      {(multiple??(s?[s]:[])).map(m=><p key={m.measure.from}>Spoken phrase · {m.measure.text} · {m.ingredientRef.text}</p>)}
      {owner&&<p>Owner revision {owner.revision} · {owner.amount?
        [owner.amount.ingredient,owner.amount.value,owner.amount.unit].join(' '):'Withdrawn'}</p>}
    </section>)}
    <p>Transcript SHA-256 · {guide.transcript}</p><p>Source SHA-256 · {origin.source}</p><p>Proxy SHA-256 · {origin.proxy}</p>
  </article>;
}
