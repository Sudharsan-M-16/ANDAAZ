import {useEffect,useMemo,useRef,useState} from 'react';
import {Icon} from '../Icons';
import {leadIn,points,type Operation,type Quote,type Target} from './catalog';
import {time,captions} from './frames';
import {Strip} from './Strip';
import {OwnerViews} from './OwnerViews';
import {measurements} from './measurements';
import {topics,type Lookup} from './retrieval';
import {Questions} from './Questions';
import {Results} from './Collection';
import {Paper,extract,download} from './Export';

import type {Measurement} from './amounts';
import {recipe} from './recipe';
import {Recipe,scopes} from './Guide';
const limit=9;
const tabs=['Actions','Transcript','Ingredients'] as const;

function WordLinks({q,seek}:{q:Quote; seek:(ms:number)=>void}){
  let end=0;
  return <p className="wordLinks">{q.words.map((w,i)=>{
    const last=end;
    end=w.finish;
    const text=points(q.line.text,w.begin,w.finish);
    const timestamp=time(w.at_ms,true);
    return <span key={i}>{points(q.line.text,last,w.begin)}
      <button onClick={()=>seek(w.at_ms)} title={timestamp} aria-label={text+' at '+timestamp}>{text}</button>
    </span>;
  })}{points(q.line.text,end)}</p>;
}

export function Workspace({index,target,src,back,amounts}:{
  amounts:Measurement[];
  index:Lookup;target:Target;src:string;back:()=>void;
}){
  const book=target.book,ch=index.books[book],o=ch.origin,actions=ch.navigation.items;
  const [line,select]=useState(target.line);
  const [action,focus]=useState(actions.findIndex(a=>a.event.line===target.line));
  const [tab,show]=useState<typeof tabs[number]>(action>=0?'Actions':'Transcript');
  const [reading,open]=useState(false);
  const [byLine,walkLines]=useState(false);
  const manual=useMemo(()=>recipe(index,book,amounts),[index,book,amounts]);
  const [filter,search]=useState('');
  const [guided,guide]=useState(false);
  const [page,paginate]=useState(Math.floor((action>=0?action:target.line)/limit));
  const [notice,warn]=useState('');
  const [track,setTrack]=useState('');
  const video=useRef<HTMLVideoElement>(null);
  const markers=useRef<HTMLDivElement>(null);
  const rows=useRef<HTMLDivElement>(null);
  const browsing=useRef(false);
  const replay=ch.replays.find(t=>t.line===line);
  const notes=o.kind==='NOTES';
  const label=o.kind==='ASR'?'Machine transcript':o.kind==='DRAFT'?'Unreviewed ASR draft':notes?'Owner notes':'Human transcript';
  const pending=useRef<number|null>(ch.quotes[target.line].line.start_ms);
  const sequenceEnd=useRef<number|null>(null);
  const [current,clock]=useState(0);
  const q=ch.quotes[line], op=actions[action] as Operation|undefined;
  const preceding=leadIn(ch,line);
  const note=ch.observations?.find(n=>n.choice.word===op?.event.word);
  const data=index.rows.find(r=>r.book===book&&r.line===line);
  const speech=useMemo(()=>data?measurements(index,data):[],[data,index]);
  const owner=ch.decisions.find(d=>d.utterance_index===line);
  const list=useMemo(()=>topics(index,book,'ingredient'),[book,index]);
  const size=tab==='Actions'?actions.length:ch.quotes.length;
  const lastPage=Math.ceil(size/limit)-1;
  const beginning=page*limit;
  const step=byLine?line:action, total=byLine?ch.quotes.length:actions.length;
  useEffect(()=>{
    const url=URL.createObjectURL(new Blob([captions(ch)],{type:'text/vtt'}));
    setTrack(url);
    document.querySelector<HTMLElement>('#title')?.focus();
    return ()=>URL.revokeObjectURL(url);
  },[ch]);
  useEffect(()=>{
    // Reveal the current action inside the two scrolling regions without moving the page.
    const bar=markers.current, list=rows.current;
    const dot=bar?.querySelector<HTMLElement>('[aria-pressed=true]');
    const row=list?.querySelector<HTMLElement>('[aria-pressed=true]');
    if(bar&&dot) {
      const box=bar.getBoundingClientRect(), current=dot.getBoundingClientRect();
      if(current.left<box.left||current.right>box.right)
        bar.scrollLeft+=current.left-box.left-(bar.clientWidth-dot.offsetWidth)/2;
    }
    if(list&&browsing.current){
      browsing.current=false;
      list.scrollTop=0;
      list.querySelector('button')?.focus();
    } else if(list&&row){
      const box=list.getBoundingClientRect(), current=row.getBoundingClientRect();
      if(current.top<box.top||current.bottom>box.bottom)
        list.scrollTop+=current.top-box.top-(list.clientHeight-row.offsetHeight)/2;
    } else if(list) list.scrollTop=0;
  },[action,line,tab,page,guided,filter,reading]);
  function seek(ms:number){
    sequenceEnd.current=null;
    const player=video.current;
    pending.current=ms;
    if(player&&player.readyState>=1){
      player.pause();
      player.currentTime=ms/1000;
    }
  }
  function choose(n:number,which?:number,pre=false){
    const a=which??actions.findIndex(u=>u.event.line===n);
    select(n);focus(a);
    if(tab==='Actions'&&a===-1)show('Transcript');
    paginate(Math.floor((tab==='Actions'&&a>=0?a:n)/limit));
    seek(Math.max(0,(which===undefined?ch.quotes[n].line.start_ms:actions[a].event.at_ms)-(pre?2000:0)));
    if(video.current&&video.current.getBoundingClientRect().bottom<120){
      video.current.focus({preventScroll:true});
      video.current.scrollIntoView({block:'start'});
    }
  }
  function move(i:number){
    if(!actions.length){choose(i);return;}
    choose(actions[i].event.line,i,true);
    show('Actions');paginate(Math.floor(i/limit));walkLines(false);search('');
  }
  function sync(player:HTMLVideoElement){
    const now=Math.round(player.currentTime*1000);
    clock(now);
    if(sequenceEnd.current!==null&&now>=sequenceEnd.current){
      sequenceEnd.current=null;player.pause();
    }
    if(pending.current!==null||guided||player.paused)return;
    const n=ch.quotes.findIndex(a=>a.line.start_ms<=now&&now<a.line.end_ms);
    if(n<0) return;
    let a=-1;
    actions.forEach(({event:e},i)=>{if(e.line===n&&(a<0||e.at_ms<=now)) a=i;});
    if(n!==line||a!==action){
      select(n);focus(a);
      if(tab==='Transcript'||(tab==='Actions'&&a>=0))paginate(Math.floor((tab==='Actions'?a:n)/limit));
    }
  }
  function follow(){
    sequenceEnd.current=null;
    video.current?.pause();
    if(!guided)walkLines(action<0);
    guide(!guided);search('');
  }
  function readLine(n:number,a?:number){
    open(false);guide(false);search('');
    show(a===undefined?'Transcript':'Actions');
    choose(n,a);
    paginate(Math.floor((a??n)/limit));
    requestAnimationFrame(()=>{
      video.current?.focus({preventScroll:true});
      video.current?.scrollIntoView({block:'start'});
    });
  }
  function playLine(){
    const player=video.current;
    if(!player)return;
    seek(preceding?.start_ms??q.line.start_ms);sequenceEnd.current=q.line.end_ms;
    void player.play().catch(()=>warn('Select Play in the video controls.'));
  }
  function changeTab(next:typeof tabs[number]){
    show(next);search('');paginate(Math.max(0,Math.floor((next==='Actions'?action:line)/limit)));
  }
  function turnPage(index:number){
    // Keep keyboard focus in the results when a page control becomes disabled.
    browsing.current=true;
    paginate(index);
  }

  return <div className="workspace">
    <div className="workTitle">
      <button className="back" onClick={back}>← Library</button>
      <h2 id="title" tabIndex={-1}>{o.title}</h2>
      <button className="outlined" aria-expanded={reading} onClick={()=>{
        video.current?.pause();open(!reading);
      }}>{reading?'Back to video':'Recipe guide'}</button>
      {!reading&&<button onClick={follow} className="outlined" aria-pressed={guided}>
        <Icon name="cue"/>{guided?'Exit follow mode':'Follow along'}
      </button>}
    </div>
    {reading&&<Recipe guide={manual} play={readLine}/>}
    <div className="columns" hidden={reading}>
      <div className="viewer">
        <video ref={video} src={src} controls playsInline preload="auto" aria-label={o.title}
          onLoadedMetadata={e=>{e.currentTarget.currentTime=(pending.current??0)/1000;}}
          onTimeUpdate={e=>sync(e.currentTarget)}
          onSeeked={e=>{pending.current=null;sync(e.currentTarget);}}
          onError={()=>warn('This browser could not play the local WebM. Try a browser with VP9 and Opus support.')}>
          {track&&<track src={track} srcLang={o.language} label={label} kind="captions" default/>}
        </video>
        {notice&&<p role="alert">{notice}</p>}
        {!!actions.length&&<div className="markers" ref={markers} aria-label="Action timeline">
          {actions.map((m,i)=><button key={i} aria-pressed={i===action} title={time(m.event.at_ms,true)+' '+m.event.term}
            aria-label={'Jump to '+m.event.term+' at '+time(m.event.at_ms,true)} onClick={()=>move(i)}>
            {i+1}</button>)}
        </div>}
        <section className="sourceQuote" aria-label="Evidence">
          <div className="split">
            <span className="eyebrow">{label} · Line {line+1}</span>
            <button className="time" onClick={()=>seek(q.line.start_ms)}><Icon name="clock" size={16}/>{time(q.line.start_ms,true)}</button>
          </div>
          {o.kind==='DRAFT'&&<p>Check the audio. Draft words may be wrong. Measurements need human review.</p>}
          {preceding&&<div className="preceding">
            <button className="time" onClick={()=>seek(preceding.start_ms)}>
              Previous line · {time(preceding.start_ms,true)}
            </button>
            <p lang={o.language}>{preceding.text}</p>
          </div>}
          <blockquote lang={o.language}>{op?<>{points(q.line.text,0,op.event.begin)}<mark>{op.event.term}</mark>
            {points(q.line.text,op.event.finish)}</>:q.line.text}</blockquote>
          {replay&&<div className="context">
            <button className="outlined ownerReplay" onClick={()=>seek(replay.at_ms)}>
              <Icon name="play"/>Owner replay · {time(replay.at_ms,true)} · revision {replay.revision}
            </button>
            {replay.at_ms>0&&<button className="outlined ownerLead" onClick={()=>seek(Math.max(0,replay.at_ms-2000))}>
              {replay.at_ms<2000?'Go to start':'Go back 2 s from replay'}
            </button>}
          </div>}
          <div className="context">
            {speech.length?speech.map(s=>{
              const tick=q.words.find(w=>w.begin===s.measure.from)?.at_ms??q.line.start_ms;
              return <button key={s.measure.from} className="measureLink" onClick={()=>seek(tick)}
                aria-label={'Hear '+s.measure.text+' '+s.ingredientRef.text+' at '+time(tick,true)}>
                <Icon name="play" size={15}/><span>Spoken phrase · <strong>{s.measure.text}</strong> · {s.ingredientRef.text}</span>
              </button>;
            }):
              (data?.terms.some(t=>t.role==='ingredient')&&<span>{notes?'Owner notes only':'Spoken amount not established'}</span>)}
            {owner&&<span>Owner revision {owner.revision} · {owner.amount?
              [owner.amount.ingredient,owner.amount.value,owner.amount.unit].join(' '):'Withdrawn'}</span>}
          </div>
          {q.words.length>0?<details>
            <summary>Jump to a word</summary><WordLinks q={q} seek={seek}/>
          </details>:<p className="sub">Timing available for the whole line only.</p>}
        </section>
        {op&&note&&<OwnerViews key={note.checksum} src={src} note={note} seek={seek} outside={op.window.outside_line}/>}
        {op&&<Strip key={op.event.word} op={op} action={action} chapter={ch} src={src} seek={seek}/>}
      </div>
      <aside aria-label="Explore the transcript">
        {guided?<section className="follow">
          <p className="eyebrow" role="status">{byLine?'Line':'Action'} {step+1} of {total}</p>
          <h3>{byLine?(notes?'Owner note':'Transcript line'):op?.event.term}</h3>
          <p>{notes?'Owner note':op?scopes[op.scope]:'Original transcript'}</p>
          <blockquote lang={o.language}>{preceding&&<>{preceding.text}<br/></>}{q.line.text}</blockquote>
          <button className="primary" onClick={playLine}><Icon name="play"/>{preceding?'Replay both lines':'Replay this line'}</button>
          <div className="split">
            <button className="outlined" disabled={step<=0} onClick={()=>byLine?choose(step-1):move(step-1)}>Previous</button>
            <button className="outlined" disabled={step+1>=total} onClick={()=>byLine?choose(step+1):move(step+1)}>Next</button>
          </div>
          <p className="sub">Check the wording in context. A mention may describe a step to skip.</p>
        </section>:<>
          <div className="tabs" aria-label="Browse evidence">
            {tabs.map(t=><button key={t} aria-pressed={tab===t} disabled={t==='Actions'&&!actions.length}
              onClick={()=>changeTab(t)}>{t}</button>)}
          </div>
          {tab!=='Actions'&&<label className="search"><Icon name="search"/>
            <input value={filter} type="search" onChange={e=>search(e.target.value)} maxLength={128}
              aria-label="Find in this recording" placeholder="Find in this recording"/>
          </label>}
          {filter.trim()?<Results index={index} book={book} query={filter} open={t=>choose(t.line)}/>:
            tab==='Ingredients'?<div className="ingredients">
              <p className="sub">{notes?'Mentioned in the notes.':'Mentioned in speech.'} Tap to see the words, including any qualifications.</p>
              {list.length?<div className="pills">{list.map(k=><button key={k} onClick={()=>search(k)}>{k}</button>)}</div>:
                <p>No indexed ingredient mentions. Search the full transcript.</p>}
            </div>:<>
              <div className="steps" ref={rows}>
                {tab==='Actions'?actions.slice(beginning,beginning+limit).map(({event:e,scope},p)=>{
                  const i=beginning+p, prefix=leadIn(ch,e.line);
                  return <button className="row" key={e.word} aria-pressed={i===action} onClick={()=>move(i)}>
                    <span>{time(e.at_ms,true)}</span><span><b>{e.term}</b> <small>{notes?'Owner note':scopes[scope]}{ch.observations?.some(o=>o.choice.word===e.word)&&' · Owner view'}</small>
                    <span className="clamp">{prefix&&prefix.text+' '}{ch.quotes[e.line].line.text}</span></span>
                  </button>;
                }):ch.quotes.slice(beginning,beginning+limit).map(({line:u},p)=>
                  <button className="row" key={p+beginning} aria-pressed={p+beginning===line} onClick={()=>choose(p+beginning)}>
                    <span>{time(u.start_ms,true)}</span><span lang={o.language}>{u.text}</span>
                  </button>)}
              </div>
              {lastPage>0&&<div className="pages">
                <button disabled={!page} onClick={()=>turnPage(page-1)}>← Previous</button>
                <span role="status">{page+1} / {lastPage+1}</span>
                <button disabled={page===lastPage} onClick={()=>turnPage(page+1)}>Next →</button>
              </div>}
            </>}
          {!notes&&<Questions lookup={index} book={book} jump={(l,a,ms)=>{choose(l,a);if(ms!==undefined)seek(ms);}}/>}
        </>}
      </aside>
    </div>
    <footer>
      <details><summary>Recording details &amp; source</summary>
        <p>{o.credit}</p>
        <p>{o.engine??'Human transcript'} · {o.language} · {o.revision}</p>
        <p>Playback · {time(current,true)}. Source offset · {time(o.offset_ms,true)}.</p>
        <p>Recording SHA-256 · {o.source}</p><p>Proxy SHA-256 · {o.proxy}</p><p>Transcript · {ch.speech}</p>
      </details>
      <div className="exports">
        <button className="outlined" onClick={()=>window.print()}>Print excerpt</button>
        <button className="outlined" onClick={()=>download(extract(index,book,amounts),'andaaz-excerpt.json')}>Save JSON</button>
      </div>
      <p className="sub">Copies contain private speech. Keep them on authorized devices.</p>
    </footer>
    <Paper guide={manual}/>
  </div>;
}
