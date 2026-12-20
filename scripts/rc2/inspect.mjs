// Exercise original controls against the isolated private job. No public requests.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readdir, lstat, readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';

const jobs = 'artifacts/rc2/intake-common/data/jobs';
const files = (await readdir(jobs)).filter(n => /^lesson-[a-f0-9]{16}\.html$/.test(n));
assert.equal(files.length, 1);
const file = jobs + '/' + files[0];
assert.ok((await lstat(file)).isFile());
const sha = buf => createHash('sha256').update(buf).digest('hex');
assert.equal(files[0], 'lesson-' + sha(await readFile(file)).slice(0, 16) + '.html');
const source = sha(await readFile(jobs + '/intake/recording'));
const root = jobs + '/private/' + source;
const result = JSON.parse(await readFile(root + '/result.json', 'utf8'));
assert.equal(result.source.sha256, source);
const browser = await chromium.launch();
process.umask(0o077);
try {
  for (const width of [1366, 360]) {
    const failures = [];
    const page = await browser.newPage({viewport:{width, height:860}, reducedMotion:'reduce', offline:true});
    page.on('pageerror', () => failures.push('page error'));
    page.on('request', r => { if (/^https?:/.test(r.url())) failures.push('unexpected HTTP'); });
    page.setDefaultTimeout(5500);
    // Observe the viewer's own image blobs. Do not issue any extra requests.
    await page.addInitScript(() => {
      const create=URL.createObjectURL.bind(URL);
      window.frameData=new Map();
      URL.createObjectURL=blob=>{
        const url=create(blob);
        if(blob.type==='image/jpeg') window.frameData.set(url,blob.arrayBuffer());
        return url;
      };
    });
    await page.goto(pathToFileURL(file).href);
    await page.locator('.privateNote').waitFor();
    await page.waitForFunction(() => document.querySelector('video')?.readyState >= 2);
    const note = await page.locator('.privateNote').textContent();
    for (const field of [result.provider.route, result.provider.model, result.source.credit]) assert.ok(note.includes(field));
    const video = page.locator('video');
    await video.evaluate(v => {v.textTracks[0].mode = 'hidden'});
    await page.waitForFunction(n => document.querySelector('video').textTracks[0].cues?.length === n, result.transcript.utterances.length);
    const tick = page.locator('.tick');
    const cues = page.locator('.cueButton');
    assert.equal(await cues.count(),result.moments.length);
    const seeks = [];
    async function pausedAt(ms) {
      await page.waitForFunction(ms => {
        const v = document.querySelector('video');
        return v.paused && !v.seeking && Math.abs(v.currentTime*1000-ms)<1;
      }, ms);
      seeks.push(await video.evaluate((v,t)=>Math.abs(v.currentTime*1000-t),ms));
    }
    let inspected = 0, abstained = 0, unknown = 0;
    for (const [i,m] of result.moments.entries()) {
      const selected=m.candidates.find(f => f.frame_id === m.alignment.frame_id);
      const line=result.transcript.utterances[m.utterance_index];
      const point=Math.max(0, (selected?.at_ms ?? line.start_ms)-2000);
      await tick.nth(i).press('Space');
      await pausedAt(point);
      await cues.nth(i).press('Enter');
      await pausedAt(point);
      assert.equal(await tick.nth(i).getAttribute('aria-current'),'true');
      assert.ok((await page.locator('blockquote').innerText()).includes(line.text));
      if (m.amounts.some(a=>a.kind==='unknown')) {
        assert.equal(await page.locator('.measures .unknown').innerText(),'Amount unknown');
        assert.equal(await page.locator('.measures b').count(),0);
        unknown++;
      }
      if (!selected) {
        assert.equal(m.alignment.kind,'abstain');
        assert.equal(await page.locator('.frameLink').count(),0);
        abstained++;
      }
      await page.locator('.compare').press('Enter');
      const modal=page.getByRole('dialog',{name:'Compare frames'});
      await modal.waitFor();
      assert.equal(await modal.getByText('Earlier and selected',{exact:true}).count(),
        selected && selected.frame_id!=='A' ? 1 : 0);
      for (const c of m.candidates) {
        const button=modal.getByRole('button',{name:new RegExp('^Inspect '+c.frame_id+' ' )});
        await button.press('Space');
        await page.waitForFunction(() => {
          const img = document.querySelector('dialog[open] figure img');
          return img?.complete && img.naturalWidth > 0;
        });
        assert.equal(await button.getAttribute('aria-pressed'),'true');
        const img=modal.locator('figure img');
        assert.ok((await img.getAttribute('alt')).startsWith('Frame ' + c.frame_id + ' '));
        const verified = await page.evaluate(async ({ms,src})=>{
          const p=JSON.parse(document.getElementById('payload').textContent);
          if (!src.startsWith('blob:')) return false;
          const original=atob(p['frame-'+ms+'.jpg']);
          const bytes=new Uint8Array(await window.frameData.get(src));
          return bytes.length===original.length && bytes.every((b,i)=>b===original.charCodeAt(i));
        },{ms:c.at_ms,src:await img.getAttribute('src')});
        assert.ok(verified);
        assert.equal(sha(await readFile(root+'/frame-'+c.at_ms+'.jpg')),c.sha256);
        inspected++;
      }
      assert.ok(await modal.evaluate(d=>d.scrollWidth<=d.clientWidth));
      await modal.locator('.jump').press('Enter');
      await pausedAt(m.candidates.at(-1).at_ms);
      await page.locator('.compare').press('Enter');
      await page.keyboard.press('Escape');
      await modal.waitFor({state:'hidden'});
      assert.equal(await page.locator('.compare:focus').count(),1);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    }
    await cues.first().press('Enter');
    await page.waitForFunction(()=>{const v=document.querySelector('video');return v.paused && !v.seeking && v.readyState>=3;});
    await page.evaluate(()=>scrollTo(0,0));
    await page.screenshot({path:'artifacts/rc2/intake-'+width+'.png', fullPage:true});
    assert.ok(inspected>0 && unknown>0 && abstained>0);
    assert.deepEqual(failures,[]);
    console.log(width+' px · '+inspected+' candidates · '+seeks.length+' keyboard seeks · max media-clock error '+Math.max(...seeks).toFixed(3)+' ms · '+unknown+' unknowns · '+abstained+' abstention · captions, attribution, focus return and width checked · no HTTP');
    await page.close();
  }
} finally {await browser.close();}
