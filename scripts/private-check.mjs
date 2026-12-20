// Verify a privately generated file in place. Never include file names or words in receipts.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { chromium } from '../frontend/node_modules/playwright/index.mjs';

const path = process.argv[2];
assert.match(path, /^data\/jobs\/lesson-[\da-f]{16}\.html$/);
const file = pathToFileURL(path).href;
const browser = await chromium.launch();
try {
  for (const width of [1366,360]) {
    const page = await browser.newPage({ viewport:{width,height:860},reducedMotion:'reduce' });
    const failures = [];
    page.on('pageerror',()=>failures.push('page error'));
    page.on('console',m=>{if(m.type()==='error') failures.push('console error')});
    await page.route(/^https?:/,route=>{failures.push('network request');return route.abort();});
    page.setDefaultTimeout(5000);
    await page.goto(file);
    await page.locator('.privateNote').waitFor();
    await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2);
    const count = await page.locator('.cueButton').count();
    const result = await page.evaluate(()=>{
      const data=JSON.parse(document.getElementById('payload').textContent);
      const result=JSON.parse(atob(data['result.json']));
      return result.moments.map(m=>m.candidates.find(f=>f.frame_id===m.alignment.frame_id)?.at_ms??null);
    });
    assert.equal(count,result.length);
    assert.equal(await page.locator('a').count(),0);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.locator('.heroPlay').click();
    await page.waitForFunction(()=>document.querySelector('video').currentTime>0.2);
    await page.locator('video').evaluate(v=>v.pause());
    for (const [i,ms] of result.entries()) {
      await page.locator('.cueButton').nth(i).click();
      if(ms===null) { assert.equal(await page.locator('.frameLink').count(),0); continue; }
      await page.locator('.frameLink').click();
      await page.waitForFunction(t=>{
        const v=document.querySelector('video');
        return v.paused && !v.seeking && Math.abs(v.currentTime*1000-t)<1;
      },ms);
    }
    await page.getByRole('button',{name:'Transcript',exact:true}).click();
    assert.ok(await page.locator('.transcript li').count()>0);
    const words = await page.evaluate(()=>{
      const data=JSON.parse(document.getElementById('payload').textContent);
      if(Object.keys(data).some(k=>!/^(?:index|words\.json|result\.json|captions\.vtt|clip\.webm|frame-\d+\.jpg)$/.test(k))) {
        throw Error('Unexpected embedded asset');
      }
      if(!data['words.json']) return [];
      return JSON.parse(atob(data['words.json'])).hits.map(w=>[w.at_ms,w.line]);
    });
    if(words.length) {
      await page.locator('.markers summary').press('Enter');
      const controls = page.locator('.markers button');
      assert.equal(await controls.count(),words.length);
      for(const index of new Set([0,Math.floor(words.length/2),words.length-1])) {
        const [ms,line] = words[index];
        await controls.nth(index).press('Enter');
        await page.waitForFunction(([t,i])=>{
          const v=document.querySelector('video');
          return !v.seeking && v.currentTime*1000>=t-1 && v.currentTime*1000<t+900 &&
            document.querySelectorAll('.transcript li button')[i].getAttribute('aria-current')==='true' &&
            document.querySelector('blockquote')?.textContent===
              '“'+document.querySelectorAll('.literal')[i].textContent+'”';
        },[ms,line]);
        await page.locator('video').evaluate(v=>v.pause());
      }
      console.log(width,'px ·',words.length,'word markers · checked first, middle and last against source lines');
    } else assert.equal(await page.locator('.markers').count(),0);
    assert.deepEqual(failures,[]);
    console.log(width,'px · local file · playback, transcript,', count,'cue controls · zero HTTP requests');
    await page.close();
  }
  const original=await readFile(path,'utf8');
  const altered=original.replace(/("clip\.webm":")([a-zA-Z])/,(_,start,c)=>start+(c==='X'?'Y':'X'));
  assert.ok(altered!==original);
  const page=await browser.newPage();
  await page.goto(file);
  await page.setContent(altered);
  await page.getByRole('alert').waitFor({timeout:5000});
  assert.equal(await page.locator('video').count(),0);
  console.log('Altered embedded video rejected');
  if(original.includes('"words.json":"')) {
    const broken = original.replace(/("words\.json":")([a-zA-Z])/,(_,prefix,c)=>prefix+(c==='X'?'Y':'X'));
    assert.ok(broken!==original);
    await page.goto(file);
    await page.setContent(broken);
    await page.getByRole('alert').waitFor({timeout:5000});
    assert.equal(await page.locator('video').count(),0);
    console.log('Altered embedded word index rejected');
  }
} finally { await browser.close(); }
