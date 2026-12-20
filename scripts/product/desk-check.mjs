// Local owner handoff only. Keep the test, rendered page and media on this machine.
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';

const edge = process.platform === 'win32';
const src = pathToFileURL('artifacts/product/ANDAAZ-review.html');
const browser = await chromium.launch(edge ? {channel:'msedge',chromiumSandbox:true,timeout:15000} : {});
const axe = readFileSync('frontend/node_modules/axe-core/axe.min.js','utf8');
const widths = edge ? [1366,360] : [1280,320];
const titleAndDescription=readFileSync('docs/submission/youtube.txt','utf8').trim().split('\n\n');
const fields = {
  ytTitle:titleAndDescription[0],
  repository:'https://github.com/Sudharsan-M-16/ANDAAZ',
  ytDescription:titleAndDescription.slice(1).join('\n\n'),
  blurb:readFileSync('docs/submission/writeup.md','utf8').trim(),
};
const entries=readFileSync('docs/submission/ANDAAZ.en.srt','utf8').trim().split('\n\n').map(block=>{
  const [,interval,...words]=block.split('\n');
  const [start,end]=interval.split(' --> ').map(t=>{
    const [h,m,s]=t.replace(',','.').split(':').map(Number);
    return h*3600+m*60+s;
  });
  return {at:(start+end)/2,text:words.join('\n')};
});
assert.equal(entries.length,37);

async function openCaptures(page,width) {
  const links=page.locator('.capture');
  assert.equal(await links.count(),2);
  for (const [index,name] of ['first','exit'].entries()) {
    const link=links.nth(index);
    assert.equal(await link.getAttribute('href'),'../film/probe/'+name+'.png');
    const [popup]=await Promise.all([page.waitForEvent('popup'),link.press('Enter')]);
    try {
      await popup.waitForLoadState('load');
      assert.equal(popup.url(),pathToFileURL('artifacts/film/probe/'+name+'.png').href);
      assert.ok(await popup.evaluate(()=>!window.opener));
      const size=await popup.locator('img').evaluate(async img=>{
        await img.decode();
        return [img.naturalWidth,img.naturalHeight];
      });
      assert.deepEqual(size,[1920,900]);
    } finally {await popup.close();}
  }
  console.log(width,'· both original 1920 × 900 SDK captures opened by keyboard with no opener');
}

async function inspectFilm(page,width) {
  const v=page.locator('video');
  const below=page.getByRole('button',{name:'Captions below video'});
  const caption=page.locator('#caption');
  await v.evaluate(m=>m.textTracks[0].mode='showing');
  await page.waitForFunction(()=>document.querySelector('video').textTracks[0].cues?.length===37);
  await below.press('Space');
  assert.equal(await below.getAttribute('aria-pressed'),'true');
  assert.equal(await v.evaluate(m=>m.textTracks[0].mode),'hidden');
  for (const {at,text} of entries) {
    await v.evaluate((m,at)=>m.currentTime=at,at);
    await page.waitForFunction(({at,text})=>{
      const m=document.querySelector('video');
      return !m.seeking && m.paused && m.readyState>=2 && Math.abs(m.currentTime-at)<.002
        && document.querySelector('#caption').textContent===text;
    },{at,text});
    const box=await caption.boundingBox();
    const player=await v.boundingBox();
    assert.ok(player && box && box.y>=player.y+player.height && box.x>=0 && box.x+box.width<=width);
  }
  for (const [at,letter,index] of [[107.8,'C',26],[115.3,'A',28]]) {
    await page.locator('[data-response="'+at+'"]').press('Enter');
    await page.waitForFunction(({at,text})=>{
      const m=document.querySelector('video');
      return document.activeElement===m && m.paused && !m.seeking && m.readyState>=2
        && Math.abs(m.currentTime-at)<.002 && document.querySelector('#caption').textContent===text;
    },{at,text:entries[index].text});
    assert.match(await page.locator('#seek').innerText(),new RegExp('frame '+letter));
    assert.equal(await page.locator('[data-second][aria-pressed="true"]').count(),0);
  }
  await page.locator('figure').screenshot({path:'artifacts/product/below-'+width+'.png'});
  await below.press('Enter');
  assert.equal(await v.evaluate(m=>m.textTracks[0].mode),'showing');
  assert.equal(await caption.textContent(),'');
  assert.ok(await caption.isHidden());
  await below.press('Space');
  await v.evaluate(m=>m.textTracks[0].mode='showing');
  await caption.waitFor({state:'hidden'});
  assert.equal(await below.getAttribute('aria-pressed'),'false');
  await v.evaluate(m=>m.textTracks[0].mode='disabled');
  await below.press('Space');
  await page.waitForFunction(text=>document.querySelector('#caption').textContent===text,entries[28].text);
  await below.press('Space');
  assert.equal(await v.evaluate(m=>m.textTracks[0].mode),'disabled');
  console.log(width,'· exact SRT at 37/37 midpoints below picture, native CC preference restored, both filmed SDK jumps paused and focused');
}
try {
  for (const width of widths) {
    const page = await browser.newPage({offline:true,viewport:{width,height:860},acceptDownloads:false});
    page.setDefaultTimeout(11000);
    const errors = [];
    page.on('pageerror', e=>errors.push(e.message.slice(0,100)));
    page.on('request', r=>{
      if (!r.url().startsWith('file:') && !r.url().startsWith('data:')) errors.push('Unexpected request');
    });
    await page.goto(src.href);
    assert.equal(await page.locator('details').count(),33);
    assert.match(await page.locator('#count').innerText(),/33 of 33/);
    assert.match(await page.locator('.hero').innerText(),/Public repository verified/);
    assert.doesNotMatch(await page.locator('.hero').innerText(),/observed private/);
    await page.getByRole('link',{name:'Prepare submission'}).press('Enter');
    await page.waitForFunction(()=>document.activeElement?.id==='handoff');
    const toggle = page.locator('#showCopy');
    assert.equal(await toggle.getAttribute('aria-expanded'),'false');
    await toggle.press('Space');
    assert.equal(await toggle.getAttribute('aria-expanded'),'true');
    for(const [id,expected] of Object.entries(fields)) {
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(()=>document.activeElement.dataset.select),id);
      await page.keyboard.press('Enter');
      const picked=await page.locator('#'+id).evaluate(node=>{
        if (!node.readOnly || node!==document.activeElement) return null;
        return node.value.slice(node.selectionStart,node.selectionEnd);
      });
      assert.equal(picked,expected);
      assert.match(await page.locator('#copy-note').innerText(),/selected/);
    }
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
    await page.locator('#copyFields').screenshot({path:'artifacts/product/desk-fields-'+width+'.png'});
    await toggle.press('Enter');
    assert.ok(await page.locator('#copyFields').isHidden());
    assert.equal(await page.locator('#copy-note').innerText(),'');
    console.log(width,'· confirmed dated public receipt and exact keyboard selection of all four RC1 text fields');
    const hrefs=await page.locator('a').evaluateAll(items=>items.map(a=>a.href));
    for (const href of hrefs) {
      assert.equal(new URL(href).protocol,'file:');
      assert.ok(existsSync(fileURLToPath(href)), 'Missing local evidence');
    }
    await openCaptures(page,width);
    const valid=await page.locator('video').evaluate(v=>[v.videoWidth,v.videoHeight,v.duration]);
    assert.match(await page.locator('.take').first().innerText(),/Frame C · 30\.750 s[\s\S]+10,184 ms/);
    assert.match(await page.locator('.take').last().innerText(),/Frame A · 30\.750 s[\s\S]+2,459 ms/);
    await page.locator('#trace').screenshot({path:'artifacts/product/takes-'+width+'.png'});
    if(edge) {
      assert.deepEqual(valid,[1920,1080,173.2]);
      assert.ok(await page.locator('video').isVisible());
      assert.ok(await page.locator('#fallback').isHidden());
      await inspectFilm(page,width);
      await page.locator('video').evaluate(v=>{ v.textTracks[0].mode='hidden'; });
      await page.waitForFunction(()=>document.querySelector('video').textTracks[0].cues?.length===37);
      for (const button of await page.locator('[data-second]').all()) {
        const at=Number(await button.getAttribute('data-second'));
        await button.press('Enter');
        await page.waitForFunction(t=>{
          const v=document.querySelector('video');
          return !v.seeking && v.paused && v.readyState>=2 && Math.abs(v.currentTime-t)<.002;
        },at);
        assert.equal(await button.getAttribute('aria-pressed'),'true');
        assert.equal(await page.locator('#seek').innerText(),await button.getAttribute('data-note'));
      }
      const sdk=page.getByRole('button',{name:'1:36 AWS'});
      await sdk.press('Space');
      await page.locator('video').evaluate(async v=>{v.muted=true; await v.play();});
      await page.waitForFunction(()=>document.querySelector('video').currentTime>96.8);
      await page.locator('video').evaluate(v=>v.pause());
      console.log(width,'Edge · five chapter seeks, 37 timed English captions, SDK playback');
    } else if(!valid[0]){
      assert.ok(await page.locator('#below').isHidden());
      assert.equal(await page.locator('[data-response]:visible').count(),0);
      assert.equal(await page.locator('.take:visible').count(),2);
      assert.equal(await page.locator('[data-second]:disabled').count(),5);
      assert.ok(await page.locator('video').isHidden());
      assert.ok(await page.locator('#fallback').isVisible());
      assert.ok(await page.locator('.chapters').isHidden());
      assert.ok(await page.locator('#fallback').evaluate(i=>i.naturalWidth>0));
      assert.match(await page.locator('#seek').innerText(),/H.264|Film unavailable/);
      console.log(width,'Chromium · unsupported media handled, original file link present');
    }
    for(const [key,visible,joint,good] of [['all',31,12,6],['pasta',7,3,0],['eggplant',14,8,6],['noodles',10,1,0]]) {
      await page.locator('#which').selectOption(key);
      const chart=page.locator('.analysis:visible');
      assert.equal(await chart.count(),1);
      assert.equal(await chart.locator('.bar b').last().textContent(),joint+'/'+visible);
      assert.equal(await chart.getByRole('row',{name:/Checked 4B/}).locator('td').last().textContent(),good+'/'+visible);
      assert.equal(await chart.locator('tbody tr').count(),8);
      if (key==='all' && !edge) await chart.screenshot({path:'artifacts/product/desk-study-'+width+'.png'});
    }
    await page.locator('#filter').selectOption('Blocked');
    assert.equal(await page.locator('details:visible').count(),4);
    const query = page.getByRole('searchbox');
    await query.fill('no-match-phrase');
    assert.match(await page.locator('#count').innerText(),/No decisions/);
    await page.getByRole('button',{name:'Clear filters'}).press('Enter');
    assert.ok(await query.evaluate(q=>document.activeElement===q));
    await query.fill('Multilingual capability');
    assert.equal(await page.locator('details:visible').count(),1);
    await page.locator('details:visible summary').press('Space');
    assert.match(await page.locator('details[open]').innerText(),/249 word edits/);
    await page.getByRole('button',{name:'Clear filters'}).click();
    await page.evaluate(()=>document.querySelectorAll('details').forEach(d=>d.open=true));
    await toggle.press('Enter');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
    await page.evaluate(axe);
    const issues = await page.evaluate(async()=>{
      const result=await window.axe.run({runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});
      return result.violations.map(v=>[v.id,v.impact,v.nodes[0].target]);
    });
    assert.deepEqual(issues,[]);
    assert.deepEqual(errors,[]);
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:'artifacts/product/desk-'+width+'.png'});
    console.log(width,'· 33 decisions, four recording views,',hrefs.length,'links, keyboard, no overflow, zero WCAG A/AA axe findings or network requests');
    await page.close();
  }
} finally { await browser.close(); }
