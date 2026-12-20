import {useEffect,useState} from 'react';
import type { Chapter } from './catalog';

export function time(t:number,precise=false) {
  const ms=Math.max(0,Math.round(t));
  return Math.floor(ms/60000)+':'+String(Math.floor(ms/1000)%60).padStart(2,'0')+
    (precise?'.'+String(ms%1000).padStart(3,'0'):'');
}

export function captions(ch:Chapter){
  const stamp=(n:number)=>new Date(n).toISOString().slice(11,23);
  const escape=(s:string)=>s.replaceAll('\u0000',' ').replace(/[\r\n]+/gu,' ').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
  return 'WEBVTT\n\n'+ch.quotes.map(({line:u})=>
    stamp(u.start_ms)+' --> '+stamp(u.end_ms)+'\n'+escape(u.text)+'\n\n').join('');
}

type Still={url:string;ms:number};
function inspect(player:HTMLVideoElement,time:number,signal:AbortSignal):Promise<Blob> {
  return new Promise((resolve,reject)=>{
    let pending=0, verified=false, settled=false;
    const fail=()=>{clear();reject(Error('Frame could not be verified'));};
    const stop=setTimeout(fail,4000);
    const clear=()=>{
      clearTimeout(stop);
      player.cancelVideoFrameCallback(pending);
      player.removeEventListener('error',fail);
      player.removeEventListener('seeked',draw);
      signal.removeEventListener('abort',fail);
    };
    function presented(_now:number,meta:VideoFrameCallbackMetadata) {
      // Skip any initial or superseded frame. Never label the nearest fallback as the target.
      if(Math.abs(meta.mediaTime*1000-time)>1.1) {
        pending=player.requestVideoFrameCallback(presented);
        return;
      }
      verified=true;
      draw();
    }
    // Chromium can present the target before the seeked event, then remain paused.
    function draw(){
      if(settled||!verified||player.seeking||player.readyState<2)return;
      settled=true;
      if(Math.abs(player.currentTime*1000-time-3)>1.1)return fail();
      const surface=document.createElement('canvas');
      const ctx=surface.getContext('2d');
      if(!ctx||player.videoWidth!==960||player.videoHeight!==540) return fail();
      surface.width=640; surface.height=360;
      ctx.drawImage(player,0,0,surface.width,surface.height);
      clear();
      surface.toBlob(blob=>blob&&!signal.aborted?resolve(blob):fail(),'image/jpeg',0.90);
    }
    player.addEventListener('error',fail,{once:true});
    player.addEventListener('seeked',draw);
    signal.addEventListener('abort',fail,{once:true});
    pending=player.requestVideoFrameCallback(presented);
    player.currentTime=(time+3)/1000;
  });
}

export function useStills(src:string,times:readonly number[]){
  const [frames,setFrames]=useState<{src:string;times:readonly number[];items:Still[];failed:boolean}>();
  useEffect(()=>{
    if(!times.length) return;
    const ctrl=new AbortController();
    const items:Still[]=[];
    const show=(failed=false)=>setFrames({src,times,items:items.slice(),failed});
    let release:()=>void=()=>{};
    // One fresh decoder per strip if Chromium loses a callback. Preserve the
    // last verified views and require the same exact timestamp on the retry.
    async function generate(){
      for(let attempt=0;attempt<2&&!ctrl.signal.aborted;attempt++){
        const player=document.createElement('video');
        player.preload='auto';player.muted=true;player.playsInline=true;
        release=()=>{
          player.onloadedmetadata=null;player.onerror=null;
          player.removeAttribute('src');player.load();
        };
        try{
          if(!player.requestVideoFrameCallback||!player.cancelVideoFrameCallback)
            throw Error('Frame callbacks unavailable');
          await new Promise<void>((resolve,reject)=>{
            const fail=()=>{clear();reject(Error('Video unavailable'));};
            const stop=setTimeout(fail,4000);
            function clear(){
              clearTimeout(stop);
              player.onloadedmetadata=null;player.onerror=null;
              ctrl.signal.removeEventListener('abort',fail);
            }
            player.onloadedmetadata=()=>{clear();resolve();};
            player.onerror=fail;
            ctrl.signal.addEventListener('abort',fail,{once:true});
            player.src=src;
          });
          while(items.length<times.length&&!ctrl.signal.aborted){
            const ms=times[items.length];
            const blob=await inspect(player,ms,ctrl.signal);
            if(ctrl.signal.aborted) return;
            items.push({ms,url:URL.createObjectURL(blob)});
            show();
          }
          return;
        }catch{
          if(ctrl.signal.aborted)return;
          if(attempt===1)show(true);
        }finally{
          release();
          release=()=>{};
        }
      }
    }
    void generate();
    return ()=>{
      ctrl.abort();release();
      items.forEach(i=>URL.revokeObjectURL(i.url));
    };
  },[src,times]);
  return frames?.src===src&&frames.times===times?frames:{items:[],failed:false};
}
