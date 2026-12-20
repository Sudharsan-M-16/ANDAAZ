// Private, offline only. Check each bound replay against the normalized source PCM.
import {strict as assert} from 'node:assert';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const [file,audio]=process.argv.slice(2);
const raw=await readFile(audio);
const offset=raw.indexOf('data')+8;
assert(offset>=44);
const samples=raw.subarray(offset);
assert.equal(samples.length,2*945984);
const browser=await chromium.launch();
try{
  for(const width of [360,1280]){
    const p=await browser.newPage({offline:true,viewport:{width,height:900}});
    p.setDefaultTimeout(10000);
    const errors=[];
    p.on('pageerror',e=>errors.push(e.name));
    p.on('request',r=>{if(!/^(file|data):/.test(r.url()))errors.push('external request')});
    await p.goto(pathToFileURL(file).href);
    await p.waitForFunction(()=>[...document.querySelectorAll('audio')].every(t=>t.readyState>=2));
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.match(await p.locator('body').innerText(),/3 searches · 1 distinct window\./);
    assert.equal(await p.getByText('Weak match',{exact:true}).count(),3);
    const tracks=await p.locator('audio').evaluateAll(es=>es.map(t=>t.getAttribute('src')));
    assert.equal(tracks.length,4);
    for(const [i,track] of tracks.entries()){
      assert(track.startsWith('data:audio/wav;base64,'));
      const wav=Buffer.from(track.split(',')[1],'base64');
      assert.equal(wav.readUInt32LE(24),16000);
      assert.equal(wav.readUInt16LE(22),1);
      assert.equal(wav.readUInt16LE(34),16);
      assert(wav.subarray(44).equals(i===0?samples:samples.subarray(2*453120,2*468720)));
    }
    for(const section of await p.locator('article').all()){
      const t=section.locator('audio');
      await t.evaluate(async a=>await a.play());
      await p.waitForFunction(()=>[...document.querySelectorAll('article audio')].some(t=>!t.paused&&t.currentTime>.05));
      await section.locator('button').press('Enter');
      await p.waitForFunction(()=>{
        const t=document.getElementById('whole');
        return document.activeElement===t&&!t.seeking&&t.paused&&Math.abs(t.currentTime-28.32)<0.001&&
          [...document.querySelectorAll('article audio')].every(a=>a.paused);
      });
      assert.match(await p.getByRole('status').innerText(),/28\.320 s/);
      await p.locator('#whole').press('Space');
      await p.waitForFunction(()=>{const t=document.getElementById('whole');return !t.paused&&t.currentTime>28.38});
      await p.locator('#whole').press('Space');
    }
    assert.deepEqual(errors,[]);
    console.log(width+' px offline · 4/4 exact sample tracks · 3/3 keyboard seeks with playback · 1 distinct position · no external requests');
    await p.close();
  }
}finally{
  await browser.close();
}
