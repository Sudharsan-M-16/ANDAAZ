// Private, transient test server and disconnected file playback only.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {chromium} from '../../frontend/node_modules/playwright/index.mjs';
const [folder, base] = process.argv.slice(2);
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+\/recipes\/[a-f0-9]{32}\/$/);
assert.match(folder, /^\/[A-Za-z0-9_./-]+\/andaaz-rehearsal-[A-Za-z0-9_-]+$/);
const recipe=JSON.parse(readFileSync(folder+'/recipes/lesson.json','utf8'));
const moments=recipe.cards.flatMap(c=>[c.start_ms,...c.frames.map(v=>v.timestamp_ms)]);
assert.equal(moments.length,28);
const file=pathToFileURL(folder+'/').href;
const axe=readFileSync('frontend/node_modules/axe-core/axe.min.js','utf8');
const browser=await chromium.launch();
try {
  for (const [width,offline] of [[360,true],[1280,false],[320,false],[1366,true]]) {
    const page=await browser.newPage({offline,viewport:{width,height:800}});
    page.setDefaultTimeout(5500);
    const prefix=offline?file:base;
    const errors=[];
    page.on('pageerror',error=>errors.push(error.name));
    page.on('console',msg=>{if(msg.type()==='error') errors.push(msg.text().split(':')[0].slice(0,60));});
    page.on('request',req=>{
      if(!req.url().startsWith(prefix) && !req.url().startsWith('data:text/vtt;')) errors.push('outside');
    });
    const url=prefix+'gallery/watch.html';
    await page.goto(url);
    if(!offline) {
      await page.reload();
      const range=await page.request.get(base+'media/clip.webm',{headers:{Range:'bytes=101-200'}});
      assert.equal(range.status(),206);
      assert.equal((await range.body()).length,100);
      assert.equal((await page.request.get(base+'private/trace.json')).status(),404);
    }
    const media=page.locator('video');
    await page.waitForFunction(()=>document.querySelector('video').readyState>=1);
    assert.equal(await media.evaluate(v=>v.paused),true);
    assert.equal(await page.locator('h1').innerText(),recipe.title);
    assert.deepEqual(await page.locator('.words').allTextContents(),recipe.cards.map(c=>c.original_quote));
    assert.equal(await page.locator('img').count(),21);
    await page.evaluate(async()=>Promise.all([...document.images].map(img=>img.decode())));
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
    assert.equal(await page.getByRole('link',{name:'Source & credits'}).getAttribute('href'),'../media/CREDITS.txt');
    assert.deepEqual(errors,[]);
    await page.waitForFunction(()=>document.querySelector('video').textTracks[0].cues?.length>0);
    const activeCaptions=await media.evaluate(v=>v.textTracks[0].cues.length);
    assert.equal(activeCaptions,readFileSync(folder+'/media/captions.vtt','utf8').split('-->').length-1);
    const controls=page.getByRole('button');
    assert.equal(await controls.count(),28);
    const times=await page.locator('.frame time').allTextContents();
    assert.deepEqual(times,recipe.cards.flatMap(c=>c.frames.map(f=>{
      const t=f.timestamp_ms;
      return Math.floor(t/60000)+':'+String(Math.floor(t/1000)%60).padStart(2,'0')+'.'+String(t%1000).padStart(3,'0');
    })));
    for (const [index,ms] of moments.entries()){
      await controls.nth(index).press('Enter');
      await page.waitForFunction(ms=>{
        const v=document.querySelector('video');
        return v.paused&&!v.seeking&&v.readyState>=2&&Math.abs(v.currentTime-ms/1000)<.01;
      },ms);
      assert.equal(await controls.nth(index).getAttribute('aria-current'),'true');
      if(width<=360 && index===24){
        await page.locator('#return').press('Enter');
        assert.equal(await controls.nth(index).evaluate(el=>el===document.activeElement),true);
      }
    }
    await media.evaluate(v=>v.play());
    await page.waitForFunction(t=>document.querySelector('video').currentTime>t/1000+0.1,moments.at(-1));
    await media.evaluate(v=>v.pause());
    await page.evaluate(axe);
    const violations=await page.evaluate(async()=>(await window.axe.run(document,{
      runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}
    })).violations.map(x=>[x.id,x.nodes[0].target]));
    assert.deepEqual(violations,[]);
    assert.deepEqual(errors,[]);
    console.log(width,offline?'offline':'nested path','· 28 keyboard seeks within 10 ms of requested player time ·',activeCaptions,'captions · playback · no external requests · axe clean');
    await page.close();
  }
} finally {await browser.close();}
