/// <reference types="vite/client" />
import {useEffect,useMemo,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import tamil from './fonts/NotoSansTamil-OFL.txt?raw';
import devanagari from './fonts/NotoSansDevanagari-OFL.txt?raw';
import {Brand,Icon} from '../Icons';
import {openReviewedLibrary} from './editHistory';
import {points,insist,type Chapter} from './catalog';
import {readProof,titles,explanations,type Claim,type Review} from './proof';
import {time,captions,useStills} from './frames';
import {normalizedLabel} from './amounts';
import './reader.css';
import './cardReader.css';

function sourceLabel(ch:Chapter){
  return ch.origin.kind==='HUMAN'?'Human transcript':'Automatic transcript · Check the wording';
}

type Focus={claim:Claim;src:string;ch:Chapter;seek:(ms:number)=>void};
function Evidence({claim:r,ch,src,seek}:Focus){
  const times=useMemo(()=>r.frames.map(f=>f.at),[r]);
  const {items,failed}=useStills(src,times);
  const text=ch.quotes[r.line].line.text;
  return <article className="cueEvidence" data-claim={r.id} data-source={r.kind}
    data-ref={r.spans.join(' ')} data-support={r.support}
    data-reason={r.unknowns.join(' ')||'TRANSCRIPT_SPAN'} aria-labelledby="line-source">
    <div className="proofBar">
      <h3 id="line-source">Transcript line {r.line+1}</h3>
      <button type="button" className="cueMoment" onClick={()=>seek(r.start)}>
        <Icon name="clock"/>{time(r.start,true)} – {time(r.stop,true)}
      </button>
    </div>
    <blockquote dir="auto" lang={ch.origin.language.split('-')[0]}>
      {points(text,0,r.begin)}<mark>{r.quote}</mark>{points(text,r.end)}
    </blockquote>
    <p className="sub" data-precision={r.precision}>{sourceLabel(ch)} · {r.precision==='WORD'?'Word timing':'Line timing'}</p>
    {r.amount&&<div className="proofMeasure" data-measure={r.amount.amount.source_span_id}>
      <Icon name="spoon"/><strong>{normalizedLabel(r.amount)}</strong>
      <span>{r.amount.amount.unit==='spoon'?'Spoon size unspecified':'Stated in the transcript'}</span>
    </div>}
    {r.unknowns.map(k=><p className="proofNotice" key={k} data-unknown={k}>{explanations[k]}</p>)}
    {r.frames.length>0&&<section className="cueImages" aria-label="Candidate views">
      <h4>Compare the frames</h4>
      <p className="sub">Possible views around the phrase. No scene or measurement has been confirmed.</p>
      <div>{r.frames.map((f,i)=>{
        const photo=items.find(item=>item.ms===f.at);
        return <button type="button" key={f.id} data-position={f.id}
          onClick={()=>seek(f.at)}>
          <span className="cueHidden">View {i+1} at </span>
          {photo?<img src={photo.url} alt=""/>:<span>{failed?'Seek in video':'Loading…'}</span>}
          <b>{time(f.at,true)}</b>{f.quality!=='OK'&&<small>{f.quality==='DARK'?'Dark':'Low detail'}</small>}
        </button>;
      })}</div>
      {failed&&<p role="status">Some frames could not be verified. Use their timestamps to check the recording.</p>}
    </section>}
    <details><summary>Source references</summary>
      <p>{r.precision==='WORD'?'The timestamp follows the marked words.':'The timestamp covers the original line.'} The ranges below count Unicode characters from zero and exclude the end position.</p>
      <ul>{r.spans.map(s=><li key={s}><code>{s}</code></li>)}</ul>
    </details>
  </article>;
}

function Viewer({src,ch,review}:{src:string;ch:Chapter;review:Review}){
  const {rows,omitted}=review;
  const valid=rows.filter((row):row is Claim=>row!==null);
  const [item,setItem]=useState<Claim|undefined>(valid[0]);
  const [track,setTrack]=useState<string>();
  const [error,alert]=useState(false);
  const video=useRef<HTMLVideoElement>(null);
  const end=useRef<number|null>(null);
  const pending=useRef<number>(item?.start??0);
  useEffect(()=>{
    const url=URL.createObjectURL(new Blob([captions(ch)],{type:'text/vtt'}));
    setTrack(url);
    return ()=>URL.revokeObjectURL(url);
  },[ch]);
  function seek(ms:number){
    pending.current=ms;
    end.current=null;
    const player=video.current;
    if(player&&player.readyState>=1){
      player.pause();
      player.currentTime=ms/1000;
    }
  }
  function choose(r:Claim){
    setItem(r);seek(r.start);
  }
  function play(){
    const player=video.current;
    if(!item||!player)return;
    seek(Math.max(0,item.start-2000));
    end.current=Math.min(item.stop+500,ch.origin.length_ms);
    void player.play().catch(e=>{if(e.name!=='AbortError') alert(true)});
  }
  const withheld=rows.length-valid.length;
  return <main className="reviewPage">
    <header><Brand/><span>Private cue review</span></header>
    <div className="reviewTitle">
      <div><p className="eyebrow">Recorded excerpt · {time(ch.origin.length_ms)}</p>
        <h2 dir="auto">{ch.origin.title}</h2></div>
      <span>{sourceLabel(ch)}</span>
    </div>
    <div className="reviewLayout">
      <section aria-label="Source recording">
        {item&&<label className="cuePicker">Jump to cue
          <select value={item.id} onChange={e=>{
            const next=valid.find(r=>r.id===e.currentTarget.value);
            if(next)choose(next);
          }}>
            {valid.map(r=><option key={r.id} value={r.id}>
              {r.id.slice(1)} · {time(r.start)} · {r.quote}
            </option>)}
          </select>
        </label>}
        <video controls playsInline ref={video} preload="auto" src={src} aria-label="Original excerpt"
          onLoadedMetadata={()=>seek(pending.current)} onError={()=>alert(true)}
          onTimeUpdate={({currentTarget:p})=>{
            if(end.current!==null&&p.currentTime*1000>=end.current){
              p.pause();end.current=null;
            }
          }}>
          {track&&<track kind="captions" srcLang={ch.origin.language.split('-')[0]}
            label={ch.origin.kind==='HUMAN'?'Transcript':'Automatic transcript'} src={track}/>}
        </video>
        {error&&<p role="alert">The recording could not play. Check the private source.</p>}
        {item&&<>
          <div className="proofBar reviewReplay">
            <button className="primary" type="button" onClick={play}><Icon name="play"/>Play excerpt</button>
            <span className="sub">Starts up to two seconds before the cue</span>
          </div>
          <Evidence claim={item} ch={ch} src={src} seek={seek}/>
        </>}
      </section>
      <section className="reviewIndex" aria-label="Spoken cues">
        <div className="proofBar"><h3>Spoken cues</h3><span>{valid.length} of {rows.length} available</span></div>
        {withheld>0&&<p className="proofNotice" role="status">{withheld} withheld after a source check. Recheck the saved cards before relying on this copy.</p>}
        {omitted>0&&<p className="proofNotice">{omitted} more outside the twelve-cue limit.</p>}
        {!rows.length&&<p>No grounded cues were found in this excerpt.</p>}
        <ol>{rows.map((r,i)=><li key={i}>{r?
          <button type="button" aria-pressed={r===item} onClick={()=>choose(r)} data-cue={r.id}>
            <span>{String(i+1).padStart(2,'0')}</span>
            <span><small>{titles[r.category]}</small><b dir="auto">{r.quote}</b></span>
            <time>{time(r.start)}</time>
          </button>:<p data-held={i+1}>Cue {i+1} · Source check failed</p>}</li>)}</ol>
      </section>
    </div>
    <footer>
      <p dir="auto">{ch.origin.credit}</p>
      <p>Offline copy · Keep this file private. Rebuild after any change to the source or transcript.</p>
    </footer>
    <details className="fonts"><summary>Font credits and licenses</summary>
      <h3>Noto Sans Tamil</h3><pre>{tamil}</pre><h3>Noto Sans Devanagari</h3><pre>{devanagari}</pre>
    </details>
  </main>;
}

const root=document.getElementById('root');
if(root){
  openReviewedLibrary(root).then(async({shelf,urls})=>{
    insist(shelf.chapters.length===1);
    const ch=shelf.chapters[0],review=await readProof(root,ch);
    createRoot(root).render(<Viewer src={urls[0]} ch={ch} review={review}/>);
  }).catch(()=>{
    root.setAttribute('role','alert');
    root.textContent='Source check failed. Rebuild this private review from the authorized recording.';
  });
}
