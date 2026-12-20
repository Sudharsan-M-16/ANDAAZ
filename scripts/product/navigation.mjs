// Exercise a specific already verified local development export. Output no speech or job paths.
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { lstatSync, readdirSync, readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve, join } from 'node:path';

const folder = resolve('artifacts/product/intake/data/jobs');
const expected = '2565c2a49625322a7e57bb43056e733e63f4e5eabd2059de92bb55ca7900efe8';
const source = '4c1dd7f9563fcea85c3e5d7f05339ef39b3a8880003965a0edadc2391f468e09';
const whole = process.argv[2] === '--lines';

async function check() {
  const file = readdirSync(folder).find(name=>{
    if (!/^lesson-[a-f0-9]{16}\.html$/.test(name)) return false;
    const path=join(folder,name);
    const info=lstatSync(path);
    return info.isFile() && info.size<15_000_000 &&
      createHash('sha256').update(readFileSync(path)).digest('hex')===expected;
  });
  if(!file) throw Error('Expected private research export is absent.');
  const browser=await chromium.launch();
  try {
    const page=await browser.newPage({viewport:{width:360,height:800},offline:true,reducedMotion:'reduce'});
    page.setDefaultTimeout(10000);
    let errors=0, network=0;
    page.on('request',r=>{if(!/^(file|data|blob):/.test(r.url())) network++;});
    page.on('pageerror',()=>errors++);
    await page.goto(pathToFileURL(join(folder,file)).href);
    await page.getByRole('button',{name:'Transcript',exact:true}).press('Enter');
    await page.getByRole('checkbox',{name:/Pause after/}).press('Space');
    if (!whole) await page.locator('.markers summary').press('Enter');
    const times=await page.evaluate(({source,whole})=>{
      const assets=JSON.parse(document.getElementById('payload').textContent);
      const result=JSON.parse(atob(assets['result.json']));
      if (result.source.sha256!==source || result.source.end_ms!==59125 || assets['review.json'])
        throw Error('Unverified development context');
      const lines=result.transcript.utterances;
      if (whole) return lines.map((line,i)=>[i,line.start_ms,line.end_ms]);
      return JSON.parse(atob(assets['words.json'])).hits.map(hit=>{
        const line=lines[hit.line];
        if (!(line.start_ms<=hit.at_ms && hit.at_ms<hit.end_ms && hit.end_ms<=line.end_ms))
          throw Error('Marker outside the parent');
        return [hit.line, hit.at_ms,line.end_ms];
      });
    },{source,whole});
    const buttons=page.locator(whole ? '.transcript li button' : '.markers button');
    assert.equal(times.length,whole ? 9 : 12);
    assert.equal(await buttons.count(),times.length);
    // Keep the real clock at 1x. Record media events before triggering each keyboard jump.
    await page.locator('video').evaluate(v=>{
      v.muted=true;
      if (v.playbackRate!==1) throw Error('unexpected playback rate');
      v.addEventListener('seeking',()=>{if(!v.paused) v.dataset.started??=String(v.currentTime);});
      v.addEventListener('playing',()=>{v.dataset.played='yes';});
    });
    for(const [i,[line,at,end]] of times.entries()) {
      await page.locator('video').evaluate(v=>{
        delete v.dataset.started;
        delete v.dataset.played;
        window.rendered=[];
        const record=(_,info)=>{
          if (!v.paused && !v.seeking) window.rendered.push(Math.round(info.mediaTime*1000));
          window.pending=v.requestVideoFrameCallback(record);
        };
        window.pending=v.requestVideoFrameCallback(record);
      });
      await buttons.nth(i).press('Enter');
      await page.waitForFunction(([line,end])=>{
        const v=document.querySelector('video');
        const active=document.querySelectorAll('.transcript li button')[line];
        return v.dataset.played==='yes' && !v.seeking && v.paused &&
          Math.abs(v.currentTime*1000-end+1)<2 && active.getAttribute('aria-current')==='true';
      },[line,end],{timeout:end-at+6500});
      const start=await page.locator('video').evaluate(v=>Number(v.dataset.started)*1000);
      console.log(whole ? 'row':'marker',i+1,'line',line+1,'requested_ms',at,'observed_seek_ms',Math.round(start),'end_minus_one_ms',end-1);
      assert.ok(Number.isFinite(start) && Math.abs(start-at)<110);
      const painted=await page.locator('video').evaluate(v=>{
        v.cancelVideoFrameCallback(window.pending);
        return window.rendered;
      });
      const inside=painted.filter(t=>t>=at && t<end);
      const before=painted.filter(t=>t<at);
      const after=painted.filter(t=>t>=end);
      assert.ok(inside.length>0);
      console.log('presented_in_window',inside.length,'first_ms',inside[0],
        'last_ms',inside.at(-1),'before',before.length,'after',after.length,
        'early_pts_ms',at-Math.min(at,...before),'late_pts_ms',Math.max(end,...after)-end);
      assert.ok(inside[0]-at<250 && end-inside.at(-1)<250);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    }
    assert.equal(network+errors,0);
    console.log('Verified all',whole ? '9 transcript lines':'12 word shortcuts',
      'on the 59.125 s private export. Keyboard, 1x, 360 px, no HTTP requests.');
  } finally { await browser.close(); }
}
check().catch(error=>{
  console.error('Private playback check failed.',error.name,'Details withheld. Inspect locally.');
  process.exitCode=1;
});
