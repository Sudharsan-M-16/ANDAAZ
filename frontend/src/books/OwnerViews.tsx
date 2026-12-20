import {useMemo} from 'react';
import {time,useStills} from './frames';
import {absence,details,order,type Observation} from './observations';

export function OwnerViews({note,src,seek,outside}:{
  note:Observation;src:string;seek:(ms:number)=>void;outside:number[];
}){
  const {choice:{frames,missing},revision}=note;
  const times=useMemo(()=>frames.map(f=>f.at_ms),[frames]);
  const {items,failed}=useStills(src,times);
  return <section className="strip noted" aria-label="Owner observation">
    <p className="eyebrow">Owner observation · revision {revision}</p>
    {missing?<p>{absence[missing]}. No visual comparison established.</p>:<>
      <h3>What to look for</h3>
      <p className="sub">The owner picked these moments. Check each detail in context.</p>
      {failed&&<p role="alert">Some pictures could not be verified. Open their times in the recording.</p>}
      <div className="picks">
        {frames.map(({at_ms:ms,detail},i)=>{
          const shot=items.find(x=>x.ms===ms);
          return <button key={ms} onClick={()=>seek(ms)} data-ms={ms}>
            {shot?<img src={shot.url} alt={'Recording at '+time(ms,true)}/>:<span className="wait">{failed?'Open':'Loading'}</span>}
            <span>{order[i]} · {time(ms,true)}</span>
            {outside.includes(ms)&&<small>Outside line</small>}
            {shot&&<small className="detail">{details[detail]}</small>}
          </button>;
        })}
      </div>
    </>}
  </section>;
}
