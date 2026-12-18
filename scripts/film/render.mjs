// All times are on a 25 fps edit timeline. Match screen PTS to the original sound.
import { mkdirSync, writeFileSync, readFileSync, existsSync, renameSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import { art, checkInputs, duration, edit, ffmpeg, film, fp, kit, raw, sha } from './common.mjs';

const parts=film+'/parts';
const frameCount=fp(duration);
const processVideo=['-threads','6','-c:v','libx264','-preset','veryfast','-crf','15','-pix_fmt','yuv420p',
  '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-r','25'];
const check=path=>JSON.parse(execFileSync('ffprobe',['-loglevel','error','-show_entries',
  'stream=nb_frames,width,height,r_frame_rate','-select_streams','v:0','-of','json',path])).streams[0];
const assertVideo=(path,count)=>{
  const track=check(path);
  assert.ok(track.width===1920 && track.height===1080 && track.r_frame_rate==='25/1' && Number(track.nb_frames)===count,
    'Frame count or format drift '+path+' '+JSON.stringify(track));
};

function captions(name,start,end) {
  const list=[];
  const files=[];
  let count=0;
  for(const [j,[at]] of edit.captions.entries()){
    const until=edit.captions[j+1]?.[0]??duration;
    const n=Math.min(fp(until),fp(end))-Math.max(fp(at),fp(start));
    if(n<=0) continue;
    count+=n;
    files.push(art+'/caption-'+j+'.png');
    list.push("file '../art/caption-"+j+".png'\nduration "+(n/25).toFixed(2));
  }
  assert.equal(count,fp(end)-fp(start));
  list.push(list.at(-1).split('\n')[0]);
  const path=parts+'/'+name+'.ffconcat';
  writeFileSync(path,list.join('\n')+'\n');
  return {path,files};
}

function render(i){
  const [start,name,kind,seek,length]=edit.shots[i];
  const end=edit.shots[i+1]?.[0]??duration;
  const count=fp(end)-fp(start);
  const {path,files}=captions(name,start,end);
  const args=['-filter_complex_threads','4','-f','concat','-safe','0','-i',path];
  const normalize='scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1';
  const freeze='tpad=stop_mode=clone:stop_duration=175';
  const steps=['[0:v]fps=25,'+normalize+'[titles]'];
  let stream=1;
  const combine=kind==='player'||kind==='raw'||kind==='return';
  if(combine||!kind){
    const plate=art+'/'+name+'.png';
    args.push('-i',plate);
    files.push(plate);
    steps.push('[1:v]'+normalize+','+freeze+(combine?'[page]':'[upper]'));
    stream++;
  }
  if(kind){
    const source=kind==='probe'?film+'/probe/command.webm':
      (kind==='player'||kind==='crop'?film+'/interaction.webm':raw);
    assert.ok(seek>=0 && (source!==raw||seek+length<=64));
    args.push('-ss',String(seek),'-t',String(length),'-i',source);
    const prepared=['setpts=(PTS-STARTPTS)*'+count+'/'+fp(length),'fps=25'];
    if(kind==='crop') prepared.push('crop=1080:540:100:180');
    const box={raw:[1152,648,684,126],return:[992,558,842,162],player:[1280,900,640,0],
      crop:[1800,900],probe:[1920,900]}[kind];
    assert.ok(box);
    const [w,h,x,y]=box;
    prepared.push(`scale=${w}:${h}:flags=lanczos:in_color_matrix=${source===raw?'bt709':'bt601'}:out_color_matrix=bt709:out_range=tv`,
      'format=yuv420p','setsar=1','tpad=stop_mode=clone:stop_duration=0.16');
    if(kind==='crop') prepared.push('pad=1920:900:60:0:color=0x243d30');
    steps.push('['+stream+':v]'+prepared.join(',')+(combine?'[motion]':'[upper]'));
    if(combine) steps.push(`[page][motion]overlay=${x}:${y}:shortest=1[upper]`);
  }
  steps.push('[upper][titles]vstack=inputs=2:shortest=1[out]');
  const out=parts+'/'+name+'.mp4';
  args.push('-filter_complex',steps.join(';'),'-map','[out]','-frames:v',String(count),'-an',...processVideo,out);
  const key=createHash('sha256').update(JSON.stringify([args,files.map(sha),sha(path),edit.recordings])).digest('hex');
  const cache=out+'.sha256';
  if(!existsSync(cache)||!existsSync(out)||readFileSync(cache,'utf8')!==key+sha(out)) {
    ffmpeg(args);
    assertVideo(out,count);
    writeFileSync(cache,key+sha(out));
    console.log(name,count,'frames');
  } else assertVideo(out,count);
  return "file '"+name+".mp4'";
}

await checkInputs();
mkdirSync(parts,{recursive:true});
const playlist=edit.shots.map((_,i)=>render(i));
writeFileSync(parts+'/scene-list.txt',playlist.join('\n')+'\n');
ffmpeg(['-f','concat','-safe','1','-i',parts+'/scene-list.txt','-c:v','copy','-an',film+'/silent.mp4']);
assertVideo(film+'/silent.mp4',frameCount);
if(!process.argv.includes('--picture-only')) {
  execFileSync(process.execPath,['scripts/film/sound.mjs'],{stdio:'inherit'});
  const output=film+'/cut.mp4';
  ffmpeg(['-i',film+'/silent.mp4','-i',film+'/master.wav','-map','0:v','-map','1:a','-map_metadata','-1',
    '-c:v','copy','-c:a','aac','-ar','48000','-ac','2','-b:a','192k','-movflags','+faststart','-t',String(duration),
    '-metadata','title=ANDAAZ | The winter table','-metadata','artist=Srisudharsan Mukundan',
    '-metadata','comment=Adapted clips from Shaai Sattar and africaricecenter under CC BY 3.0. Credits and AI disclosure in the film.',output]);
  assertVideo(output,frameCount);
  renameSync(output,kit+'/ANDAAZ.mp4');
}
console.log(frameCount,'frames at 25 fps ·',duration,'seconds');
