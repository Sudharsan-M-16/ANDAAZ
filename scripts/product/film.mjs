// Offline production only. Keep the original competition edit and the branch cut independent.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import { fp, ffmpeg, read, sha, development, raw } from '../film/common.mjs';
import { build } from './player.mjs';

export const cut=read('scripts/product/cut.json');
export const dir='artifacts/product/director';
export const work=dir+'/render';
export const master='artifacts/submission/ANDAAZ.mp4';
assert.match(cut.take,/^take[0-9]+$/);
export const take=dir+'/'+cut.take;
export const player=take+'/player.webm';
export const capture=read(take+'/capture.json');
const title=txt=>'<h1>'+txt+'</h1>';
const label=txt=>'<div class="kicker">'+txt+'</div>';
const note=txt=>'<p class="note">'+txt+'</p>';
const image=(file,cls='')=>'<img class="'+cls+'" alt="" src="data:image/'+
  (file.endsWith('png')?'png':'jpeg')+';base64,'+readFileSync(file).toString('base64')+'">';
const photo=(name,cls='')=>image(take+'/'+name+'.png',cls);
const frame=(ms,folder='lesson')=>image('frontend/dist/'+folder+'/frame-'+ms+'.jpg');
const icon=readFileSync('frontend/src/Icons.tsx','utf8').split('function Brand()')[1]
  .match(/<svg[^]*?<\/svg>/)[0].replaceAll('strokeWidth','stroke-width')
  .replaceAll('strokeLinecap','stroke-linecap').replaceAll('strokeLinejoin','stroke-linejoin');
const mark='<div class="mark">'+icon+'ANDAAZ</div>';
const guide=(name,heading,sub,foot)=>'<aside class="guide">'+mark+'<div>'+label(name)+
  title(heading)+note(sub)+'</div><div class="detail">'+foot+'</div></aside>';
const over=(name,heading,body)=>'<section class="full"><div class="folio">'+mark+label(name)+
  '</div>'+title(heading)+body+'</section>';
const insert=(name,heading,sub)=>'<aside>'+mark+'<div>'+label(name)+title(heading)+note(sub)+
  '</div><div class="smallCredit">Shaai Sattar &nbsp; · &nbsp; CC BY 3.0</div></aside>';
const contain=(name,cls='')=>'<div class="center">'+photo(name,cls)+'</div>';
const water=frame(30750)+'C &nbsp; · &nbsp; 0:30.750';
const cards={
  unknown:over('Spoken line &nbsp; / &nbsp; 0:42.125','A picture of sugar. <em>No spoken amount.</em>',
    '<div class="spreads">'+frame(42125)+photo('sugar')+'</div>'),
  find:guide('01 &nbsp; / &nbsp; Find','A phrase<br>you <em>remember.</em>','Search the cook’s words.',
    frame(52000)+'Mugu Bondibai · Shaai Sattar'),
  line:guide('02 &nbsp; / &nbsp; Listen','What does<br><em>Mugu</em> mean?','Play one line at a time.',
    '<div class="quotemark">“Mugu is the Maldivian word for lentils.”</div>Automatic transcript · 0:05.180'),
  moments:guide('03 &nbsp; / &nbsp; Choose','When does<br>the <em>water</em><br>go in?','Jump to the second cue.',water),
  measures:insert('Mugu Bondibai','Two spoken<br><em>measures.</em>','“one cup”<br>“two and a half cups”'),
  inspect:guide('04 &nbsp; / &nbsp; Inspect','The water<br><em>pour.</em>','Three candidate frames.',water),
  compare:guide('05 &nbsp; / &nbsp; Compare','A moment<br><em>earlier.</em>','Check the sequence yourself.',
    frame(29375)+'B &nbsp; · &nbsp; 0:29.375'),
  closeup:contain('pair','manual'),
  back:guide('06 &nbsp; / &nbsp; Return','Back to the<br><em>recording.</em>','A picture is a place to start.',water),
  next:guide('Mugu Bondibai','What does<br>the cook<br><em>say?</em>','Look for the amount label.',
    frame(42125)+'Sugar &nbsp; · &nbsp; 0:42.125'),
  sugar:insert('A different kind of cue','How much<br><em>sugar?</em>','What does the cook say?'),
  detail:over('Sugar &nbsp; / &nbsp; 0:42.125','The amount <em>stays open.</em>',
    '<div class="spreads">'+frame(42125)+photo('sugar')+'</div>'),
  mix:guide('07 &nbsp; / &nbsp; Check','No frame<br><em>selected.</em>','The cook’s words remain.',
    '<div class="quotemark">“Mix for a minute”</div>Source audio · 0:44.300'),
  manual:contain('manual','manual'),
  route:over('From the Evidence page','Where <em>AWS Strands Agents</em> fits',
    '<div class="route">'+photo('route')+'</div><div class="meta">Local processing &nbsp; / &nbsp; text and images in &nbsp; / &nbsp; validated choice or abstention out</div>'),
  saved:contain('ordered','ordered'),
  results:contain('comparison','study'),
  hits:'<article class="data"><div>'+mark+label('Jollof · provisional AI labels')+
    title('Which frame<br><em>landed inside?</em>')+note('6 matched instructions<br>8 missed instructions')+
    '</div><figure>'+photo('comparison')+'</figure></article>',
  error:over('Jollof rice · africaricecenter · CC BY 3.0','The right time. <em>The wrong description.</em>',
    '<div class="spreads error">'+frame(161000,'held-out')+photo('wrong')+'</div>'+
    '<div class="meta">Excerpt 0:42.000 &nbsp; · &nbsp; Original recording 2:41.000</div>'),
  mobile:'<article class="portable"><div>'+mark+label('The mobile cookbook')+
    title('Bring the <em>recording</em><br>into the kitchen.')+note('Two credited excerpts.<br>No sign-in required.')+
    '</div><div class="phones">'+photo('mobile')+photo('choice')+'</div></article>',
  texture:'<div class="texture">'+mark+label('The original cue')+title('How thick?')+
    photo('thicken')+'</div><div class="textureCredit">Mugu Bondibai &nbsp; · &nbsp; Shaai Sattar &nbsp; · &nbsp; CC BY 3.0</div>',
  poster:'<article class="poster thumb"><div>'+mark+label('Product preview · Local Strands Agents')+
    title('Find the<br><em>moment.</em>')+note('Mugu Bondibai &nbsp; · &nbsp; Shaai Sattar &nbsp; · &nbsp; CC BY 3.0')+
    '</div><figure>'+frame(30750)+'</figure></article>'
};

export function checkInput(){
  assert.equal(cut.end,173.2);
  assert.equal(sha(master),cut.master);
  assert.equal(sha(raw),development.sha256);
  assert.equal(sha(take+'/capture.json'),cut.capture);
  assert.equal(capture.commit,build.product_commit);
  assert.equal(capture.archive,build.preview_sha256);
  assert.equal(sha(player),capture.movie.sha256);
  for(const [name,item] of Object.entries(capture.photos)){
    assert.match(name,/^[a-z]+$/);
    assert.equal(sha(take+'/'+name+'.png'),item.sha256);
  }
  assert.deepEqual(capture.events.map(v=>v.time),[0,7579,28750,30750,30750,40125,42125,42300]);
  assert.deepEqual(capture.events.map(v=>v.selected),[null,null,'0:30.750','0:30.750','0:30.750','0:42.125','0:42.125',null]);
  assert.ok(capture.events.slice(-3).every(e=>e.unknown));
  for(const list of [cut.shots,cut.captions]){
    assert.equal(list[0][0],0);
    for(const [i,[start]] of list.entries()){
      assert.equal(start,fp(start)/25);
      assert.ok((list[i+1]?.[0]??cut.end)>start);
    }
  }
  for(const [at,name,kind,seek,len] of cut.shots) {
    assert.match(name,/^[a-z]+$/);
    assert.ok(cards[name] || kind==='master');
    const j=cut.shots.findIndex(s=>s[0]===at);
    const length=(cut.shots[j+1]?.[0]??cut.end)-at;
    if(kind==='source') assert.ok(seek>=0 && seek+length<=64);
    if(kind==='screen') assert.ok(seek>=0 && seek+(len??length)<=capture.movie.duration_ms/1000);
  }
  assert.deepEqual(cut.voice,[36.24,4.94,2.92]);
}

export function subtitles(){
  const stamp=t=>new Date(Math.round(t*1000)).toISOString().slice(11,23).replace('.',',');
  return cut.captions.map(([at,name,txt],i)=>[i+1,stamp(at)+' --> '+stamp(cut.captions[i+1]?.[0]??cut.end),
    (name==='Source audio'?'[Cook] ':'')+txt+'\n'].join('\n')).join('\n');
}

async function plates(){
  checkInput();
  mkdirSync(work,{recursive:true});
  const style=readFileSync('scripts/film/film.css','utf8')+
    '.guide h1{font-size:70px}.guide .kicker{letter-spacing:2px}.center .manual{height:844px}'+
    '.portable>div:first-child{width:960px}.portable h1{font-size:71px}.phones{margin-right:135px}'+
    '.topics{font-size:22px}.thumb .kicker{font-size:21px}';
  const browser=await chromium.launch();
  try {
    const page=await browser.newPage({offline:true});
    async function draw(name,body,height=900){
      await page.setViewportSize({width:1920,height});
      await page.setContent('<!doctype html><html lang="en"><meta charset="utf-8"><style>'+style+'</style><body>'+body+'</body></html>');
      const issues=await page.evaluate(async()=>{
        await document.fonts.ready;
        await Promise.all(Array.from(document.images,i=>i.decode()));
        return [...document.querySelectorAll('h1,.note,.mark,.kicker,.topics,.words,.detail,.meta,.smallCredit,.textureCredit')].filter(el=>{
          const r=el.getBoundingClientRect();
          return r.x<0 || r.y<0 || r.right>innerWidth || r.bottom>innerHeight ||
            el.scrollWidth>el.clientWidth+1 || (el.className==='words'&&r.height>120);
        }).map(n=>n.innerText);
      });
      assert.deepEqual(issues,[],name+' overflow '+JSON.stringify(issues));
      await page.screenshot({path:work+'/'+name+'.png'});
    }
    for(const [name,body] of Object.entries(cards)) await draw(name,body,name==='poster'?1080:900);
    for(const [i,[,tag,txt]] of cut.captions.entries()){
      const esc=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
      await draw('caption-'+i,'<footer><div class="topics">'+esc(tag)+'</div><div class="words">'+esc(txt)+'</div></footer>',180);
    }
    writeFileSync(work+'/ANDAAZ-product.en.srt',subtitles());
    ffmpeg(['-i',work+'/poster.png','-vf','scale=1280:720:flags=lanczos','-frames:v','1','-update','1','-q:v','2',work+'/product-thumbnail.jpg']);
    console.log(Object.keys(cards).length,'plates ·',cut.captions.length,'caption cues · no text overflow');
  } finally { await browser.close(); }
}

if(process.argv.includes('--plates')) await plates();
