/// <reference types="vite/client" />
import {useLayoutEffect,useRef,useState} from 'react';
import tamil from './fonts/NotoSansTamil-OFL.txt?raw';
import devanagari from './fonts/NotoSansDevanagari-OFL.txt?raw';
import {createRoot} from 'react-dom/client';
import {Brand} from '../Icons';
import {openReviewedLibrary} from './editHistory';
import {type Target} from './catalog';
import {indexBooks,type Lookup} from './retrieval';
import {Collection} from './Collection';
import {Workspace} from './Workspace';
import {readAmounts,type Measurement} from './amounts';
import './reader.css';

function Reader({index,urls,amounts}:{index:Lookup;urls:string[];amounts:Measurement[][]}){
  const [target,open]=useState<Target|null>(null);
  const previous=useRef<HTMLElement|null>(null);
  useLayoutEffect(()=>{
    if(target||!previous.current)return;
    // Restore during the commit. A queued animation frame could steal the
    // next keypress and reopen the recording that the reader just left.
    const trigger=previous.current;
    previous.current=null;
    if(trigger.isConnected&&trigger!==document.body)trigger.focus();
    else document.querySelector<HTMLInputElement>('.collection input')?.focus();
  },[target]);
  return <main>
    <header><Brand/><span>Private library</span></header>
    <div hidden={!!target}>
      <Collection index={index} urls={urls} open={t=>{
        previous.current=document.activeElement instanceof HTMLElement?document.activeElement:null;
        open(t);
      }}/>
      <footer><p>Offline copy · Keep this file private. Recordings are excerpts. Check details against the source.</p></footer>
      <details className="fonts">
        <summary>Font credits and licenses</summary>
        <h3>Noto Sans Tamil</h3><pre>{tamil}</pre>
        <h3>Noto Sans Devanagari</h3><pre>{devanagari}</pre>
      </details>
    </div>
    {target&&<Workspace amounts={amounts[target.book]} index={index} src={urls[target.book]} target={target} back={()=>open(null)}/>}
  </main>;
}

const container=document.getElementById('root');
if(container){
  openReviewedLibrary(container).then(async({shelf,urls})=>{
    const amounts=await readAmounts(container,shelf.chapters);
    const index=indexBooks(shelf.chapters);
    createRoot(container).render(<Reader amounts={amounts} index={index} urls={urls}/>);
  }).catch(()=>{
    container.setAttribute('role','alert');
    container.textContent='This private library could not be verified. Rebuild it from the authorized recordings.';
  });
}
