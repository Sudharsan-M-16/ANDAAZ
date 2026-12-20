// Offline UI checks only. The supplied choices are disposable test data.
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {readFile,writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const path=process.argv[2], html=await readFile(path);
assert.equal(path,'data/jobs/books/library-'+createHash('sha256').update(html).digest('hex')+'.html');
const start=html.indexOf('id="books">')+'id="books">'.length;
const manifest=JSON.parse(Buffer.from(html.subarray(start,html.indexOf('</script>',start)).toString(),'base64'));
const [ch]=manifest.chapters;
assert.equal(manifest.version,'private-books-3');
assert.equal(ch.observations.length,3);
assert(!JSON.stringify(ch).includes('Disposable test only'));

const browser=await chromium.launch();
try {
  for(const width of [360,1280]){
    const page=await browser.newPage({offline:true,viewport:{width,height:860}});
    page.setDefaultTimeout(12000);
    const errors=[];
    page.on('pageerror',e=>errors.push(e.name));
    page.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push('request');});
    await page.goto(pathToFileURL(path).href);
    await page.locator('.cover').press('Enter');
    const section=page.getByRole('region',{name:'Owner observation'});
    const markers=page.locator('.markers button');
    const input=page.getByRole('textbox',{name:'Question about this recording'});
    await page.waitForFunction(()=>document.querySelector('.viewer video')?.readyState>=2);
    const jump=ms=>page.waitForFunction(t=>{
      const v=document.querySelector('.viewer video');
      return v.paused&&!v.seeking&&Math.abs(v.currentTime*1000-t)<2;
    },ms);
    await section.locator('img').nth(1).waitFor();
    assert.equal(await section.locator('.detail').count(),2);
    await input.fill('What can I see at action 1?');
    await input.press('Enter');
    await page.locator('.uncertain').waitFor();
    await markers.nth(1).press('Enter');
    assert.match(await section.innerText(),/inconclusive/);
    assert.equal(await section.locator('img').count(),0);
    await input.fill('What can I see at action 3?');
    await input.press('Enter');
    await page.getByRole('button',{name:/Owner view · revision 3/}).press('Enter');
    await jump(12875);
    assert.equal(await markers.nth(2).getAttribute('aria-pressed'),'true');
    await section.locator('img').nth(2).waitFor();
    await page.waitForFunction(()=>Array.from(document.querySelectorAll('.noted img')).every(i=>i.naturalWidth===640));
    const details=await section.locator('.detail').allTextContents();
    assert.deepEqual(details,['A utensil is among the food.','A continuous stream of liquid is visible.','Several distinct cut pieces are visible.']);
    const entries=section.locator('button');
    for(const [index,ms] of [8250,12875,16250].entries()){
      const button=entries.nth(index);
      assert.equal(await button.getAttribute('data-ms'),String(ms));
      await button.press('Enter');
      await jump(ms);
    }
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
    if(process.env.ANDAAZ_VIEW_CHECK==='1')await writeFile(
      new URL('../artifacts/product/test-only-views-'+width+'.png',import.meta.url),
      await section.screenshot(),{flag:'wx',mode:0o600});
    const pending=page.waitForEvent('download');
    await page.getByRole('button',{name:'Save JSON'}).press('Enter');
    const data=JSON.parse(await readFile(await (await pending).path(),'utf8'));
    assert.equal(data.version,'transcript-extract-4');
    assert.deepEqual(data.statements.flatMap(s=>s.ownerViews??[]),ch.observations);
    assert.ok(!JSON.stringify(data).includes('Disposable test only'));
    assert.equal(data.statements[1].quote.speech,ch.speech);
    await page.emulateMedia({media:'print'});
    assert.match(await page.locator('.paper').innerText(),/Owner observation · revision 3 · Earlier 0:08.250 · Focus 0:12.875 · Later 0:16.250/);
    await page.close();
    assert.deepEqual(errors,[]);
    console.log(width+'px · pair, no comparison, three verified views, four precise keyboard seeks, owner citations, JSON, print, no HTTP.');
  }
  const page=await browser.newPage({offline:true});
  await page.addInitScript(()=>{Object.defineProperty(HTMLVideoElement.prototype,'requestVideoFrameCallback',{value:undefined});});
  await page.goto(pathToFileURL(path).href);
  await page.locator('.cover').press('Enter');
  await page.locator('.markers button').nth(2).press('Enter');
  await page.locator('.noted [role=alert]').waitFor();
  assert.equal(await page.locator('.noted .detail,.noted img').count(),0);
  assert.equal(await page.locator('.noted button').count(),3);
  await page.close();
  console.log('Unavailable decoder callback · zero visual descriptions, all three replay links preserved.');
} finally { await browser.close(); }
