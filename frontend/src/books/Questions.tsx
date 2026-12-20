import {useState} from 'react';
import {Icon} from '../Icons';
import {ask,type Lookup} from './retrieval';
import {points} from './catalog';
import {inquire,type Fragment,type Passages,type Response} from './inquiry';
import {time} from './frames';

const descriptions:Record<Passages['intent'],string>={
  lines:'Where it comes up in the recording',
  before:'The preceding line of speech',
  after:'The next line of speech',
  near:'Ingredients mentioned in the same phrase',
  cue:'Sensory words in the transcript',
  wording:'How the speaker put it'
};

function Reference({source,open,language}:{source:Fragment;open:(line:number)=>void;language:string}){
  const {quote,prior,details}=source;
  let pos=0;
  return <div className="sourcePassage">
    {prior&&<button className="quoteLink" onClick={()=>open(prior.line)}>
      <b>Previous line · {time(prior.start_ms,true)}</b><span lang={language}>{prior.text}</span>
    </button>}
    <button className="quoteLink resultLine" onClick={()=>open(quote.line)}>
      <b>Line {quote.line+1} · {time(quote.start_ms,true)} · {quote.kind}</b>
      <span lang={language}>{details.map(part=>{
        const last=pos;
        pos=part.to;
        return <span key={part.from}>{points(quote.text,last,part.from)}<mark>{part.text}</mark></span>;
      })}{points(quote.text,pos)}</span>
    </button>
  </div>;
}

function Answers({reply,open,language}:{reply:Passages;open:(line:number)=>void;language:string}){
  const {intent,results,anchor}=reply;
  return <div className="passages">
    <p role="status"><strong>{descriptions[intent]}</strong></p>
    {intent==='wording'&&<p className="sub">Keep the speaker’s qualifications. A typical or approximate amount can vary.</p>}
    {intent==='near'&&<p className="sub">These are nearby words only. Other lines may use different wording. Check for alternatives or warnings.</p>}
    {intent==='cue'&&<p className="sub">Check the cook’s words against the recording. The picture may show something else.</p>}
    {anchor&&<p className="sub">This follows the order of speech. The cook may act earlier or later.</p>}
    {results.map(part=><Reference key={part.quote.line} source={part} open={open} language={language}/>)}
    {anchor&&<><p className="sub">The line you asked about</p><Reference source={anchor} open={open} language={language}/></>}
  </div>;
}

export function Questions({lookup,book,jump}:{lookup:Lookup;book:number;jump:(line:number,action?:number,focus?:number)=>void}){
  const [draft,setDraft]=useState('');
  const [reply,respond]=useState<Response|null>(null);
  const answer=reply?.kind==='passages'?null:reply;
  const sample=lookup.rows.find(r=>r.book===book&&r.terms.some(t=>t.role==='ingredient'))?.terms.find(t=>t.role==='ingredient');
  const ingredient=sample?.key??'garlic';
  const examples=['What did they say about '+ingredient+'?', 'What was said after '+ingredient+'?',
    'What amount was mentioned for '+ingredient+'?', 'What cue is mentioned for '+ingredient+'?',
    'Which ingredients are mentioned with chopping?'];
  const unreviewed=lookup.books[book].origin.kind==='DRAFT';
  const submit=(s:string)=>{setDraft(s);respond((unreviewed?ask:inquire)(lookup,s,book));};
  const evidence=answer&&answer.kind!=='unknown'
    ?answer.kind==='stated'?answer.value.context:answer.evidence:null;
  return <section className="questions" aria-label="Ask this recording">
    <h3>Ask this recording</h3>
    <p className="sub">{unreviewed?'Locate a phrase in the draft. Check the audio before relying on the transcription.':'Find a spoken phrase or an amount. Try “Where is salt mentioned?” or “How much salt?”'}</p>
    {!!lookup.books[book].observations?.length&&<p className="sub">Try “What can I see at action 1?” for an owner’s view.</p>}
    {!unreviewed&&<details className="templates">
      <summary>More ways to ask</summary>
      <p className="sub">Choose a question to try it. Edit the term to search for something else.</p>
      {examples.map(q=><button key={q} onClick={()=>submit(q)}>{q}</button>)}
    </details>}
    <form onSubmit={e=>{e.preventDefault();submit(draft);}}>
      <input aria-label="Question about this recording" value={draft} onChange={e=>{setDraft(e.target.value);respond(null);}}
        maxLength={140} placeholder="How much…" />
      <button className="primary" disabled={!draft.trim()}>Ask</button>
    </form>
    {reply?.kind==='passages'&&<Answers reply={reply} open={jump} language={lookup.books[book].origin.language}/>}
    <div role="status">{answer?.kind==='unknown'&&<p className="uncertain">{answer.reason}</p>}
    {answer?.kind==='unknown'&&!!answer.related?.length&&<div className="hearMentions">
      <p className="sub">Check the wording in the recording</p>
      {answer.related.map(ref=><button key={ref.line} onClick={()=>jump(ref.line)}>
        <Icon name="source"/>Line {ref.line+1} · {time(ref.start_ms,true)}
      </button>)}
    </div>}
    {evidence&&<div className="answer">
      {answer?.kind==='owner'&&<p>Owner confirmation · revision {answer.revision} · {answer.ingredient} · <strong>{answer.measurement}</strong></p>}
      {answer?.kind==='stated'&&<p>Transcript · <strong>{answer.value.measure.text}</strong> · {answer.value.ingredientRef.text}</p>}
      {answer?.kind==='views'&&<button onClick={()=>jump(evidence.line,answer.action,answer.focus)}>
        Owner view · revision {answer.revision} · Open focus at {time(answer.focus,true)}
      </button>}
      {(answer?.kind==='location'||answer?.kind==='views')&&answer.preceding&&<>
        <blockquote>“{answer.preceding.text}”</blockquote>
        <button onClick={()=>jump(evidence.line-1)}>Previous line · {time(answer.preceding.start_ms,true)}</button>
      </>}
      <blockquote>“{evidence.text}”</blockquote>
      <button onClick={()=>jump(evidence.line)}><Icon name="source" />{lookup.books[book].origin.title} · {time(evidence.start_ms,true)} · {evidence.kind}</button>
    </div>}</div>
  </section>;
}
