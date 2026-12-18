// Compose editorial cards and timed captions from the licensed sources and real browser captures.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import { art, checkInputs, duration, edit, ffmpeg, film, kit, raw } from './common.mjs';

await checkInputs();
const style=readFileSync('scripts/film/film.css','utf8');
const brand=readFileSync('frontend/src/Icons.tsx','utf8').split('function Brand()')[1]
  .match(/<svg[^]*?<\/svg>/)[0].replaceAll('strokeWidth','stroke-width')
  .replaceAll('strokeLinecap','stroke-linecap').replaceAll('strokeLinejoin','stroke-linejoin');
const logo=`<div class="mark">${brand}ANDAAZ</div>`;
const image=(path,css='')=>`<img class="${css}" alt="" src="data:image/${path.endsWith('.png')?'png':'jpeg'};base64,${readFileSync(path).toString('base64')}">`;
const picture=(name,css='')=>image(film+'/screen/'+name+'.png',css);
const shot=(ms,css='',dir='lesson')=>image(`frontend/dist/${dir}/frame-${ms}.jpg`,css);
const still=(key,seconds)=>{
  const file=art+'/'+key+'.png';
  assert.ok(seconds>=0&&seconds<64);
  if(!existsSync(file)||process.argv.includes('--extract')) {
    ffmpeg(['-ss',String(seconds),'-i',raw,'-frames:v','1','-an','-vf','scale=1920:1080:flags=lanczos',file]);
  }
  return image(file);
};
const bowl=still('pudding-1s',1.04);
const spoon=still('spoon-52s',52.2);
const list=still('list-13s',13.6);
const clay=t=>`<em>${t}</em>`;
const kicker=t=>`<div class="kicker">${t}</div>`;
const title=t=>`<h1>${t}</h1>`;
const note=t=>`<div class="note">${t}</div>`;
const credit='Shaai Sattar &nbsp; · &nbsp; CC BY 3.0';
const lead=(chapter,head,sub,pic='')=>`<aside>${logo}<div>${kicker(chapter)}${title(head)}${note(sub)}</div><div class="smallCredit">${credit}</div></aside><div class="insert">${pic}</div>`;
const over=(head,small,body)=>`<section class="full"><div class="folio">${logo}${kicker(small)}</div>${title(head)}${body}</section>`;
const guide=(chapter,head,under,still,source)=>`<aside class="guide">${logo}<div>${kicker(chapter)}${title(head)}${note(under)}</div>
   <div class="detail">${still}${source}</div></aside>`;
const cards={
  opening:lead('Mugu Bondibai','What does<br>'+clay('“thicken”')+'<br>look like?','Maldivian lentil pudding'),
  question:lead('The next question','How much<br>'+clay('sugar?'),'Listen to the cook.'),
  graphic:lead('Source · 0:13.600','There it is.<br>'+clay('One cup.'),'A detail from the screen.<br>ANDAAZ only extracts<br>measures from speech.',list),
  unknown:over('A picture of sugar. '+clay('No spoken amount.'),'Lesson detail · 0:42.125',
    `<div class="spreads">${shot(42125)}${picture('sugar')}</div>`),
  dinner:`<article class="poster"><div>${logo}${kicker('Winter Hacks · 2026')}${title('Your first<br>festive dinner<br>'+clay('away from home.'))}${note('The winter table &nbsp; / &nbsp; Mugu Bondibai')}</div><figure>${bowl}</figure></article>`,
  cookbook:`<div class="center">${picture('archive')}</div>`,
  portable:`<article class="portable"><div>${logo}${kicker('The mobile cookbook')}${title('Follow along<br>'+clay('in the kitchen.'))}${note('Two credited excerpts.<br>Open either one without signing in.')}</div><div class="phones">${['mobile','phone','phonepair'].map(n=>picture(n)).join('')}</div></article>`,
  moments:guide('01 &nbsp; / &nbsp; Choose','Seven<br>'+clay('moments.'),'One 64-second excerpt.',bowl,'Mugu Bondibai · Shaai Sattar'),
  ingredients:guide('02 &nbsp; / &nbsp; Listen','Two spoken<br>'+clay('measures.'),'“one cup”<br>“two and a half cups”',shot(29375),'Candidate B &nbsp; · &nbsp; 0:29.375'),
  inspection:guide('03 &nbsp; / &nbsp; Inspect','The water<br>'+clay('pour.'),'Three candidate frames.',shot(30750),'Selected C &nbsp; · &nbsp; 0:30.750'),
  return:guide('04 &nbsp; / &nbsp; Replay','Back at<br>'+clay('the pour.'),'The player pauses here.',shot(30750),'Selected C &nbsp; · &nbsp; 0:30.750'),
  quantity:guide('05 &nbsp; / &nbsp; Check','What was<br>'+clay('said?'),'Look for the amount label.',shot(42125),'Sugar &nbsp; · &nbsp; 0:42.125'),
  voice:guide('06 &nbsp; / &nbsp; Listen','The cook’s<br>'+clay('words.'),'The duration is spoken.<br>Ingredient amounts stay open.',
    '<div class="quotemark">“Mix for a minute”</div>','Audio starts at 0:44.300'),
  path:over('Where '+clay('AWS Strands Agents')+' fits','From the Evidence page',
    `<div class="route">${picture('route')}</div><div class="meta">Local recording &nbsp; / &nbsp; timed speech + pictures &nbsp; / &nbsp; validated frame or abstention</div>`),
  selected:image(film+'/probe/first.png','whole'),
  success:image(film+'/probe/exit.png','whole'),
  saved:`<div class="center">${picture('ordered','ordered')}</div>`,
  study:`<div class="center">${picture('comparison','study')}</div>`,
  hits:`<article class="data"><div>${logo}${kicker('Jollof · provisional AI labels')}${title('Which frame<br>'+clay('landed inside?'))}${note('6 matched instructions<br>8 missed instructions')}</div><figure>${picture('comparison')}</figure></article>`,
  error:over('The right time. '+clay('The wrong description.'),'Jollof rice · africaricecenter · CC BY 3.0',
    `<div class="spreads error">${shot(161000,'','held-out')}${picture('wrong')}</div><div class="meta">Excerpt 0:42.000 &nbsp; · &nbsp; Original recording 2:41.000</div>`),
  speed:over('One local '+clay('comparison run.'),'Jollof rice · Evidence page',`<div class="metrics">${picture('performance')}</div>`),
  texture:`<div class="texture">${logo}${kicker('The original cue')}${title('How thick?')}${picture('thicken')}</div>
      <div class="textureCredit">Mugu Bondibai &nbsp; · &nbsp; ${credit}</div>`,
  endpaper:`<article class="poster end"><div>${logo}${kicker('The winter table')}${title('Learn the<br>moment,<br>'+clay('not just<br>the recipe.'))}${note('Mugu Bondibai &nbsp; / &nbsp; '+credit)}</div><figure>${spoon}</figure></article>`,
  credits:`<section class="full credits"><div class="folio">${logo}${kicker('Winter Hacks · 2026')}</div>
  <h1>From the <em>original recordings</em></h1>
  <div class="sources">
    <div>${bowl}<div><h2>Easy Maldivian Dessert Recipe - Maldives Traditional Food</h2>Shaai Sattar &nbsp; · &nbsp; CC BY 3.0</div></div>
    <div>${shot(161000,'','held-out')}<div><h2>AfricaRice Recipes -- Jollof rice</h2>africaricecenter &nbsp; · &nbsp; CC BY 3.0</div></div></div>
  <p>Excerpts edited, captioned and annotated. Source links in the description.<br>creativecommons.org/licenses/by/3.0/</p>
  <div class="by">Built by Srisudharsan Mukundan &nbsp; · &nbsp; Inspired by WeMakeDevs’ “Andaaz Se”</div></section>`,
  thumbnail:`<article class="poster thumb"><div>${logo}${kicker('Winter Hacks · AWS Strands Agents')}${title('What does<br>'+clay('“thicken”')+'<br>look like?')}${note('Mugu Bondibai &nbsp; · &nbsp; '+credit)}</div><figure>${spoon}</figure></article>`
};

const browser=await chromium.launch();
const page=await browser.newPage();
await page.route('**/*',route=>route.abort());
async function capture(name,markup,width=1920,height=900){
  await page.setViewportSize({width,height});
  await page.setContent(`<!doctype html><html lang="en"><meta charset="utf-8"><style>${style}</style><body>${markup}</body></html>`);
  const overflow=await page.evaluate(async()=>{
    await document.fonts.ready;
    await Promise.all([...document.images].map(pic=>pic.decode()));
    return [...document.querySelectorAll('h1,h2,.note,.folio,.by,.words,.kicker,.mark,.topics,.detail')].filter(element=>{
      const r=element.getBoundingClientRect();
      return r.x<0 || r.y<0 || r.right>innerWidth || r.bottom>innerHeight ||
        element.scrollWidth>element.clientWidth+2 || (element.className==='words' && r.height>120);
    }).map(n=>n.textContent);
  });
  assert.deepEqual(overflow,[],name+' exceeds its frame');
  return page.screenshot({path:art+'/'+name+'.png'});
}
const stamp=value=>new Date(Math.round(value*1000)).toISOString().slice(11,23).replace('.',',');
const srt=[];
try {
  for (const [name,body] of Object.entries(cards)) {
    await capture(name,body,1920,name==='thumbnail'?1080:900);
  }
  for(const [i,[at,tag,line]] of edit.captions.entries()){
    const end=edit.captions[i+1]?.[0]??duration;
    const escape=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
    const body=`<footer><div class="topics">${escape(tag)}</div><div class="words">${escape(line)}</div></footer>`;
    await capture('caption-'+i,body,1920,180);
    srt.push(`${i+1}\n${stamp(at)} --> ${stamp(end)}\n${tag==='Source audio'?'[Cook] ':''}${line}\n`);
  }
} finally { await browser.close(); }
writeFileSync(kit+'/ANDAAZ.en.srt',srt.join('\n'));
ffmpeg(['-i',art+'/thumbnail.png','-vf','scale=1280:720:flags=lanczos','-frames:v','1','-q:v','2',kit+'/thumbnail.jpg']);
console.log(Object.keys(cards).length,'editorial images,',srt.length,'caption cues, SRT and thumbnail rendered.');
