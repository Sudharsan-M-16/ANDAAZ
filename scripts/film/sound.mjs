// Original instrumental score. Generate every sample here, without external music,
// synthetic voices or an audio service. Leave space for the creator's recorded voice.
import { writeFileSync } from 'node:fs';
import { duration, edit, ffmpeg, film, raw } from './common.mjs';

const rate=48000, frames=Math.round(duration*rate), tau=2*Math.PI;
const left=new Float32Array(frames),right=new Float32Array(frames);
const clamp=value=>Math.max(0,Math.min(1,value));
let state=483;
function rand(){state=(Math.imul(state,1664525)+1013904223)>>>0;return state/4294967296;}

function note(at,key,gain,pan,length,voice='felt'){
  const first=Math.round((at+rand()*.009)*rate);
  const f=440*Math.pow(2,(key-69)/12);
  const g=gain*(.9+rand()*.15),gl=g*Math.sqrt(1-pan),gr=g*Math.sqrt(1+pan);
  const timbre={
    felt:[1,.40,.23,.115,.03,.041],
    low:[1,.36,.14,.05],
    chime:[1,.18,.085,.036],
    string:[1,.32,.19,.12,.08,.03],
  }[voice];
  for(const [k,weight] of timbre.entries()){
    const speed=tau*f*(k+1)*(1+(voice==='chime'?.003:.0003)*k*k+(rand()-.5)*.0011)/rate;
    const decay=Math.exp(-(3.7+k*1.9)/(rate*length));
    const attack=1/(rate*(voice==='string'?.16:voice==='low'?.032:.006));
    const phase=rand()*tau;
    let magnitude=weight;
    const end=Math.min(frames-first,Math.floor(rate*length));
    for(let j=0;j<end;j++){
      const sample=magnitude*Math.sin(speed*j+phase)*Math.min(1,j*attack)*Math.min(1,(end-j)/(rate*.052));
      magnitude*=decay;
      left[first+j]+=gl*sample;
      right[first+j]+=gr*sample;
    }
  }
}

function brush(at,level,low){
  const first=Math.floor(at*rate);
  let last=0;
  for(let j=0;j<rate*.24 && j+first<frames;j++){
    const t=j/rate;
    const noise=rand()*2-1;
    const sound=low ? Math.sin(tau*(66*t-1.25*Math.exp(-t*34)))*Math.exp(-t*22) :
      (noise-last)*Math.exp(-t*41)*.45;
    last=noise;
    const sample=level*sound*Math.min(1,t/.006)*clamp((.24-t)/.06);
    left[j+first]+=sample;
    right[j+first]+=sample*.9;
  }
}

const chords=[
  [38,54,57,61,64,69], [37,52,57,59,64,69], [35,50,54,57,62,66], [31,50,54,59,62,69],
  [40,52,55,59,64,66], [42,50,57,61,64,69], [31,50,55,59,62,66], [33,52,55,59,62,64]
];
const phrases=[
  [[.5,69],[1.25,73],[2,76],[3.5,74]], [[.5,73],[2,69]], [[0,66],[1.5,69],[2,73],[3,71]], [[1,69]],
  [[.5,66],[1,67],[2.5,71],[3,74]], [[0,76],[1.5,73],[2.5,69]], [[1.5,67],[2,66],[3,62]], [[.5,64],[3.5,61]]
];
const beat=2/3;
for(let bar=0;bar<60;bar++){
  const start=12.36+bar*4*beat;
  const step=bar>=56?[4,6,7,0][bar-56]:bar%8;
  const [bass,...chord]=chords[step];
  const detail=bar<3||bar>=56||(bar>=30&&bar<41);
  note(start,bass,.16,0,2.95,'low');
  if(!detail)note(start+2.52*beat,bass+12,.059,.04,1.34,'low');
  for(const [i,pitch] of chord.slice(0,4).entries()){
    note(start+i*.027,pitch,.05,i%2?.36:-.34,3.68,'string');
    note(start+beat*.05+i*.036,pitch,.068,i%2?.12:-.2,2.45);
  }
  const order=bar%2?[3,2,4,1]:[1,3,4,2];
  if(bar<59) for(const [i,k] of order.entries()){
    note(start+beat*[.77,1.52,2.26,3.04][i],chord[k],detail?.036:.059,i%2?.42:-.46,1.65,'felt');
  }
  if([0,2,5,6].includes(Math.floor(bar/8))&&bar<56){
    for(const [place,pitch] of phrases[step]){
      note(start+beat*place,pitch,.064,.09,1.88,'chime');
      note(start+beat*place+.012,pitch-12,.048,-.22,1.25);
    }
  }
  if(!detail){
    for(let i=0;i<8;i++)brush(start+beat*(i*.5+(i%2?.04:0)),i%2?.009:.014,false);
    for(const i of [0,2.51])brush(start+i*beat,.076,true);
  }
}
// Quiet stereo room reflections and fades. Duck the score over existing source music.
const output=new Float32Array(frames*2);
for(let i=0;i<frames;i++){
  const t=i/rate;
  if(i>=11597) {
    left[i]+=.19*right[i-11597]+.1*left[i-2681];
    right[i]+=.19*left[i-9743]+.1*right[i-3449];
  }
  let level=clamp((t-12.36)/.52)*clamp((duration-t)/2.86);
  for(const [at,,length] of edit.sound) {
    level*=clamp(Math.max((at-t)/.67,(t-at-length)/.65));
  }
  output[i*2]=level*left[i];
  output[i*2+1]=level*right[i];
}
writeFileSync(film+'/music.f32',Buffer.from(output.buffer));
const labels=edit.sound.map((_,i)=>'[s'+i+']').join('');
const graph=['[0:a]asplit='+edit.sound.length+labels];
for(const [i,[at,source,length]] of edit.sound.entries()){
  if(source+length>64 || at+length>duration) throw Error('Unauthorized excerpt');
  const fade=i===0?.12:.1;
  graph.push(`[s${i}]atrim=start=${source}:duration=${length},asetpts=PTS-STARTPTS,afade=t=in:d=${fade},afade=t=out:st=${length-.18}:d=0.18,adelay=${Math.round(at*1000)}:all=1[v${i}]`);
}
graph.push('[1:a]volume=-0.5dB[music]');
graph.push(edit.sound.map((_,i)=>'[v'+i+']').join('')+`amix=inputs=${edit.sound.length}:normalize=0,volume=0dB[voice]`);
graph.push('[music][voice]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.76:level=0:latency=1[out]');
ffmpeg(['-i',raw,'-f','f32le','-ar',String(rate),'-ac','2','-i',film+'/music.f32','-filter_complex',graph.join(';'),
  '-map','[out]','-ar',String(rate),'-ac','2','-c:a','pcm_s24le',film+'/master.wav']);
