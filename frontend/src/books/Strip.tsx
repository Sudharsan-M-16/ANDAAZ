import {useMemo,useState} from 'react';
import type {Activity,Chapter,Operation} from './catalog';
import {time,useStills} from './frames';

export function neighbors(w:Operation['window'],ms:number){
  if(!Number.isSafeInteger(ms)||ms%125||ms<w.start_ms||ms>=w.stop_ms)throw Error('Invalid time');
  return [ms-375,ms,ms+375].filter(t=>w.start_ms<=t&&t<w.stop_ms);
}

type Jump=(ms:number)=>void;
function Around({op,ms,src,seek,activity,outside}:{
  op:Operation; ms:number; src:string; seek:Jump; activity?:Activity; outside:(t:number)=>boolean;
}){
  const steps=useMemo(()=>neighbors(op.window,ms),[op.window,ms]);
  const {items,failed}=useStills(src,steps);
  const [current,setCurrent]=useState(ms);
  const hasCut=activity?.pixels.slice(steps[0]/125+1,steps[steps.length-1]/125+1)
    .some(([, ,difference,share])=>difference>=35000&&share>=650);
  return <div className="near" role="group" aria-label="Moments around selection">
    <p className="eyebrow">Around {time(ms,true)}</p>
    <p className="sub">Step through nearby frames, 375 ms apart. {hasCut&&'A sudden image change may be an edit or camera movement.'}</p>
    {failed&&<p role="alert">A neighboring frame could not be verified. Check the recording.</p>}
    <div className="picks">
      {steps.map(t=>{
        const shot=items.find(x=>x.ms===t);
        const label=t<ms?'Before':t===ms?'Picked':'After';
        return <button key={t} data-ms={t} aria-pressed={current===t}
          aria-label={label+' '+time(t,true)+(outside(t)?' outside speech':'')}
          onClick={()=>{seek(t);setCurrent(t);}}>
          {shot?<img src={shot.url} alt={'Recording at '+time(t,true)}/>:<span className="wait">{failed?'Open':'Loading'}</span>}
          <span>{label}</span><small>{time(t,true)}</small>
          <small>{outside(t)?'Outside line':'In line'}</small>
        </button>;
      })}
    </div>
  </div>;
}

export function Strip({op,action,chapter,src,seek}:{
  op:Operation;action:number;chapter:Chapter;src:string;seek:Jump;
}){
  const [moving,setMoving]=useState(false);
  const [pinned,pin]=useState<number[]>([]);
  const alternate=chapter.activity?.positions[action];
  const times=moving&&alternate?alternate:op.window.times;
  const {items,failed}=useStills(src,times);
  const line=chapter.quotes[op.event.line].line;
  const outside=(t:number)=>t<line.start_ms||t>=line.end_ms;
  const chosen=items.filter(i=>pinned.includes(i.ms));
  function switchView(mode:boolean){
    if(mode===moving)return;
    setMoving(mode);pin([]);
  }
  return <section className="strip" aria-label="Candidate views">
    <div className="split"><h3>Look around the words</h3>
      {!!pinned.length&&<button className="link" onClick={()=>pin([])}>Clear picks</button>}
    </div>
    {alternate&&<div className="chooseViews" role="group" aria-label="Frame selection">
      <button aria-pressed={!moving} onClick={()=>switchView(false)}>By time</button>
      <button aria-pressed={moving} onClick={()=>switchView(true)}>By image change</button>
    </div>}
    <p className="sub">{moving?'Nearby changes may come from the camera. Check the footage. ':''}
      Pick one view to see its neighbors, or two to three to compare.</p>
    {failed&&<p role="alert">Some frames couldn’t be checked. Open the times in the player.</p>}
    <div className="stripGrid">
      {times.map(ms=>{
        const image=items.find(i=>i.ms===ms);
        const active=pinned.includes(ms);
        return <button key={ms} data-ms={ms} aria-label={'View '+time(ms,true)+(outside(ms)?' outside speech':'')}
          aria-pressed={active} onClick={()=>{
            seek(ms);
            if(image) pin(active?pinned.filter(t=>t!==ms):[...pinned.slice(-2),ms]);
          }}>
          {image?<img src={image.url} alt={'Recording at '+time(ms,true)}/>:<span className="wait">{failed?'Open':'Loading'}</span>}
          <span>{time(ms,true)}</span>
          <small>{outside(ms)?'Outside line':'In line'}</small>
        </button>;
      })}
    </div>
    {chosen.length===1&&<Around key={chosen[0].ms} ms={chosen[0].ms} op={op} src={src} seek={seek}
      activity={chapter.activity} outside={outside}/>}
    {chosen.length>=2&&<div className="picks">
      {chosen.map(({ms,url},i)=><button key={ms} onClick={()=>seek(ms)}>
        <img src={url} alt={'Recording at '+time(ms,true)}/>
        <span>{i===0?'Earlier':i===chosen.length-1?'Later':'Between'} · {time(ms,true)}</span>
      </button>)}
    </div>}
  </section>;
}
