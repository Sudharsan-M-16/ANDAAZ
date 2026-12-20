// In-memory form exercise only. Never open the media, tick the attestation or save a review.
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const source=readFileSync('artifacts/product/reserve/index.html','utf8');
assert.doesNotMatch(source,/pumpkin|74–164|USDA|90 seconds|track src|predictions\.json/i);
assert.match(source,/CC BY 4\.0/);
const markup=source.replace('src="clip.webm"','').replace(/const manifest = \{.*?\};/,
  'const manifest = {testOnly:true};');
assert.doesNotMatch(markup,/src=|[a-f0-9]{64}/);
const browser=await chromium.launch();
try {
  for (const width of [360,1280]){
    const page=await browser.newPage({viewport:{width,height:850},offline:true,acceptDownloads:false});
    page.on('pageerror',e=>{throw e;});
    page.on('request',()=>{throw Error('form tried to fetch data');});
    await page.setContent(markup);
    await page.evaluate(()=>{
      // Capture only the non-scoring Blob in memory. No file download or real clip identity.
      URL.createObjectURL=blob=>{window.note=blob;return 'blob:example';};
      HTMLAnchorElement.prototype.click=()=>{};
    });
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const accept=page.getByRole('checkbox',{name:/I reviewed/});
    const save=page.getByRole('button',{name:'Save a screening note'});
    const send=page.getByRole('button',{name:'Download private labels'});
    const reason=page.getByRole('combobox',{name:/Reason for screening/});
    assert.ok(await save.isDisabled() && await accept.isDisabled() && await send.isDisabled());
    await reason.selectOption('no_spoken_instructions');
    await save.press('Enter');
    const note=await page.evaluate(async()=>JSON.parse(await window.note.text()));
    assert.deepEqual(note,{manifest:{testOnly:true},status:'screening_only',reason:'no_spoken_instructions',
      rows:[],independent:false,eligible_for_scoring:false});
    await page.locator('#quote').fill('synthetic layout check');
    assert.ok(await reason.isDisabled() && await save.isDisabled());
    await page.locator('#start').fill('83');
    await page.locator('#end').fill('85');
    await page.locator('#visible').selectOption('speech');
    await page.getByRole('button',{name:'Add instruction'}).click();
    assert.equal(await page.locator('ol li').count(),0);
    await page.locator('#end').fill('84');
    await page.getByRole('button',{name:'Add instruction'}).click();
    assert.equal(await page.locator('ol li').count(),1);
    assert.ok(await send.isDisabled() && !await accept.isChecked() && await reason.isDisabled());
    await page.getByRole('button',{name:'Remove'}).press('Enter');
    assert.ok(await send.isDisabled() && await reason.isEnabled() && await accept.isDisabled());
    await page.close();
    console.log(width,'px · in-memory test only · zero-row screen kept separate, bounds and draft states enforced');
  }
  console.log('No recording loaded, no independence confirmation and no worksheet saved.');
} finally {await browser.close();}
