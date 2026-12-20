// One cut on the RC1 clock. Source sound and the SDK recording retain their original timing.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { ffmpeg, raw, sha, fp } from '../film/common.mjs';
import { checkInput, cut, work, player, master, subtitles } from './film.mjs';

const file=name=>work+'/'+name;
const framesIn=path=>Number(execFileSync('ffprobe',['-v','error','-select_streams','v:0',
  '-show_entries','stream=nb_frames','-of','csv=p=0',path],{encoding:'utf8'}));
const codec=['-threads','6','-c:v','libx264','-preset','veryfast','-crf','15','-pix_fmt','yuv420p',
  '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-r','25'];
const rgb='scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1';
const freeze='tpad=stop_mode=clone:stop_duration=24';

function render([at,name,kind,start,recorded],index){
  const end=cut.shots[index+1]?.[0]??cut.end;
  const count=fp(end)-fp(at);
  const length=(recorded??(count/25));
  assert.ok(count>0 && count<=24*25);
  const list=[],sources=[];
  let frames=0;
  for(const [i,[time]] of cut.captions.entries()){
    const n=Math.min(fp(cut.captions[i+1]?.[0]??cut.end),fp(end))-Math.max(fp(at),fp(time));
    if(n<=0) continue;
    list.push("file 'caption-"+i+".png'\nduration "+(n/25).toFixed(2));
    sources.push(sha(file('caption-'+i+'.png')));
    frames+=n;
  }
  assert.equal(frames,count);
  list.push(list.at(-1).split('\n')[0]);
  const manifest=file(name+'.ffconcat');
  writeFileSync(manifest,list.join('\n')+'\n');
  const args=['-filter_complex_threads','4','-f','concat','-safe','1','-i',manifest];
  const graph=['[0:v]fps=25,'+rgb+'[sub]'];
  if(kind==='master'){
    args.push('-ss',String(at),'-t',String(length),'-i',master);
    graph.push('[1:v]crop=1920:900:0:0,fps=25,setsar=1,tpad=stop_mode=clone:stop_duration=0.12[top]');
    sources.push(cut.master);
  }else{
    const artwork=file(name+'.png');
    sources.push(sha(artwork));
    args.push('-i',artwork);
    graph.push('[1:v]'+rgb+','+freeze+(kind?'[still]':'[top]'));
    if(kind){
      assert.ok(['screen','source'].includes(kind));
      const insert=kind==='screen'?player:raw;
      const [w,h,x,y]=kind==='screen'?[1280,900,640,0]:
        name==='texture'?[992,558,842,162]:[1152,648,684,126];
      sources.push(sha(insert));
      args.push('-ss',String(start),'-t',String(length),'-i',insert);
      graph.push('[2:v]fps=25,scale='+w+':'+h+':flags=lanczos:in_color_matrix='+
        (kind==='screen'?'bt601':'bt709')+':out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1,'+freeze+'[clip]');
      graph.push('[still][clip]overlay='+x+':'+y+':shortest=1[top]');
    }
  }
  graph.push('[top][sub]vstack=inputs=2:shortest=1[out]');
  const result=file(name+'.mp4');
  args.push('-filter_complex',graph.join(';'),'-map','[out]','-frames:v',String(count),'-an',...codec,result);
  const key=createHash('sha256').update(JSON.stringify([args,sources,sha(manifest)])).digest('hex');
  const cache=result+'.key';
  if(!existsSync(cache)||!existsSync(result)||readFileSync(cache,'utf8')!==key+sha(result)){
    ffmpeg(args);
    assert.equal(framesIn(result),count,name);
    writeFileSync(cache,key+sha(result));
    console.log(name,count,'frames');
  }else assert.equal(framesIn(result),count,name);
  return "file '"+name+".mp4'";
}

checkInput();
assert.equal(readFileSync(file('ANDAAZ-product.en.srt'),'utf8'),subtitles());
const playlist=cut.shots.map(render);
writeFileSync(file('clips.txt'),playlist.join('\n')+'\n');
const [at,start,len]=cut.voice;
const duck="volume='1-0.94*min(clip((t-"+(at-.25)+")/0.25,0,1),clip(("+(at+len+.38)+"-t)/0.38,0,1))':eval=frame";
const audio=['[1:a]aresample=48000,'+duck+'[bed]',
  '[2:a]atrim=start='+start+':duration='+len+',asetpts=PTS-STARTPTS,aresample=48000,'+
  'afade=t=in:d=0.08,afade=t=out:st='+(len-.15)+':d=0.15,adelay='+Math.round(at*1000)+':all=1[voice]',
  '[bed][voice]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.80:level=0:latency=1[out]'];
const path=file('ANDAAZ-product.mp4');
ffmpeg(['-f','concat','-safe','1','-i',file('clips.txt'),'-i',master,'-i',raw,'-filter_complex',audio.join(';'),
  '-map','0:v','-map','[out]','-map_metadata','-1','-c:v','copy','-c:a','aac','-ar','48000','-ac','2',
  '-b:a','192k','-t',String(cut.end),'-movflags','+faststart','-metadata','title=ANDAAZ | Private product preview',
  '-metadata','artist=Srisudharsan Mukundan','-metadata',
  'comment=Excerpts by Shaai Sattar and africaricecenter under CC BY 3.0. Branch preview with recorded Strands calls. AI-assisted production.',path]);
assert.equal(framesIn(path),fp(cut.end));
console.log('Private cut',fp(cut.end),'frames · SHA-256',sha(path));
