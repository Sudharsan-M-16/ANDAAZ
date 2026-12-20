import {useState} from 'react';
import {Icon} from '../Icons';
import {normalizedLabel} from './amounts';
import {amountLabel,type Guide} from './recipe';
import {time} from './frames';
import {download} from './Export';

export const scopes={
  mention:'Spoken mention',completed:'Earlier action',qualified:'Check the wording',non_use:'Caution or non-use'
};

type Play=(line:number,action?:number)=>void;

export function Recipe({guide,play}:{guide:Guide;play:Play}){
  const {origin,ingredients,statements,actionWords}=guide;
  const [key,set]=useState('');
  const [part,change]=useState<'recording'|'ingredients'>('recording');
  const selected=ingredients.find(g=>g.key===key);
  const chosen=new Set(selected?.occurrences.map(c=>c.line));
  const ordered=actionWords.map((a,id)=>({...a,id}));
  const notes=origin.kind==='NOTES';
  const draft=origin.kind==='DRAFT';
  return <section className="recipe" aria-label="Recipe guide">
    <div className="intro">
      <div>
        <p className="eyebrow">{notes?'Owner notes':draft?'Unreviewed draft':origin.kind==='ASR'?'Machine transcript':'Human transcript'} · {time(origin.length_ms)}</p>
        <h3>From this recording</h3>
        <p>Read the excerpt in order or follow an ingredient. Check each line for cautions and choices. Steps and amounts may be missing.</p>
      </div>
      <div className="split">
        <button className="outlined" onClick={()=>window.print()}>Print guide</button>
        <button className="outlined" onClick={()=>download(guide,'andaaz-guide.json')}>Save guide JSON</button>
      </div>
      <p className="sub">Both copies include all lines and owner edits. Keep them private.</p>
    </div>
    <div role="group" className="pills parts" aria-label="Guide section">
      <button aria-pressed={part==='recording'} onClick={()=>change('recording')}>In order</button>
      <button aria-pressed={part==='ingredients'} onClick={()=>change('ingredients')}>Ingredients mentioned</button>
    </div>
    {part==='ingredients'?<>
      <p className="sub">Index terms include alternatives and things to leave out. Times open the original words. No amounts have been added together.</p>
      {ingredients.length?<ul className="inventory">{ingredients.map(g=>
        <li key={g.key}>
          <div><b>{g.key}</b><p className={g.amount.kind==='unknown'?'sub':'sourced'}>{amountLabel(g.amount)}</p></div>
          <div className="pills">{[...new Set(g.occurrences.map(c=>c.line))].map(line=>
            <button key={line} aria-label={g.key+' · line '+(line+1)} onClick={()=>play(line)}>
              <Icon name="clock" size={14}/>{time(statements[line].quote.start_ms,true)}
            </button>)}</div>
          <button className="link" onClick={()=>{set(g.key);change('recording')}}>Read mentions</button>
        </li>)}</ul>:<p>No indexed ingredients. Read the recording for the exact words.</p>}
    </>:<>
      <label>Show lines about
        <select value={key} onChange={e=>set(e.target.value)}>
          <option value="">Everything</option>
          {ingredients.map(g=><option key={g.key} value={g.key}>{g.key}</option>)}
        </select>
      </label>
      <p role="status" className="sub">{selected?chosen.size+' of ':''}{statements.length} lines{selected?' · '+amountLabel(selected.amount):' · '+ordered.length+' action mentions'}</p>
      <ol className="directions">
        {statements.map(({quote:q,preceding,owner,stated,multiple,normalized,ownerReplay,ownerViews})=>{
          if(selected&&!chosen.has(q.line))return null;
          const steps=ordered.filter(a=>a.ref.line===q.line);
          return <li key={q.line} value={q.line+1}>
            <button className="time" onClick={()=>play(q.line)} aria-label={'Open line '+(q.line+1)}>
              <Icon name="clock" size={16}/>Line {q.line+1} · {time(q.start_ms,true)}
            </button>
            {preceding&&<p className="sub" lang={origin.language}>{preceding.text}</p>}
            <p lang={origin.language}>{q.text}</p>
            {!!steps.length&&<div className="pills">
              {steps.map(({id,ref,scope,at_ms})=><button onClick={()=>play(q.line,id)} key={id} className="actionWord">
                <span lang={origin.language}>{ref.text}</span>
                {(notes||scope!=='mention')&&<small>{notes?'Owner note':scopes[scope]}</small>}
                <small>{time(at_ms,true)}</small>
              </button>)}
            </div>}
            {normalized?.map(m=><p className="sourced" key={m.amount.source_span_id}>Stated · {normalizedLabel(m)}</p>)}
            {(multiple??(stated?[stated]:[])).map(s=><p key={s.measure.from} className="sourced">Transcript · {s.measure.text} · {s.ingredientRef.text}</p>)}
            {owner&&<p>Owner revision {owner.revision} · {owner.amount?[owner.amount.ingredient,owner.amount.value,owner.amount.unit].join(' '):'Withdrawn'}</p>}
            {(ownerReplay||ownerViews)&&<p className="sub">Open this line to see the owner’s review.</p>}
          </li>;
        })}
      </ol>
    </>}
    <p className="sub">{origin.credit}</p>
  </section>;
}
