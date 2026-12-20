// Fault injection only. Exercise the actual isolated decoder, never replace its frames.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';
const file=process.argv[2];
assert.match(file,/^artifacts\/ultimate\/books\/library-[0-9a-f]{64}\.html$/);
const sha=createHash('sha256').update(await readFile(file)).digest('hex');
assert.equal(file,'artifacts/ultimate/books/library-'+sha+'.html');
const browser=await chromium.launch();
try{
  // Switch by keyboard before the first paint after returning to the library.
  // The previous cover must never steal a user's newer focus.
  const quick=await browser.newPage({offline:true,viewport:{width:360,height:900}});
  await quick.goto(pathToFileURL(file).href);
  const covers=quick.locator('.cover');
  await covers.first().press('Enter');
  await quick.locator('.back').waitFor();
  const result=await quick.evaluate(async()=>{
    const [first,second]=document.querySelectorAll('.cover');
    document.querySelector('.back').click();
    await Promise.resolve();
    const returned=document.activeElement===first;
    second.focus();
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    return {returned,kept:document.activeElement===second};
  });
  console.log('Fast keyboard navigation',result);
  assert.deepEqual(result,{returned:true,kept:true});
  await quick.keyboard.press('Enter');
  await quick.locator('.viewer video').waitFor();
  assert.equal(await quick.locator('#title').innerText(),(await covers.nth(1).locator('.dish').textContent()).trim());
  await quick.close();
  for(const fault of ['dropped','wrong','cancel']){
    const page=await browser.newPage({offline:true});
    page.setDefaultTimeout(15000);
    await page.addInitScript(mode=>{
      const original=HTMLVideoElement.prototype.requestVideoFrameCallback;
      const seen=new Set();
      window.testCount=()=>seen.size;
      HTMLVideoElement.prototype.requestVideoFrameCallback=function(callback){
        if(this.isConnected)return original.call(this,callback);
        seen.add(this);
        if(mode==='wrong')return original.call(this,(ts,metadata)=>callback(ts,{...metadata,mediaTime:999}));
        if(seen.size===1)return original.call(this,()=>{});
        return original.call(this,callback);
      };
    },fault);
    await page.goto(pathToFileURL(file).href);
    await page.locator('.cover').first().press('Enter');
    await page.locator('.markers button').first().waitFor();
    await page.waitForFunction(()=>window.testCount()>0);
    if(fault==='cancel') await page.locator('.markers button').nth(1).press('Enter');
    await page.waitForFunction(()=>document.querySelectorAll('.stripGrid img').length===6||
      !!document.querySelector('[role=alert]'));
    const result=await page.evaluate(()=>({decoders:window.testCount(),
      visible:document.querySelectorAll('.stripGrid img').length,
      errors:document.querySelectorAll('[role=alert]').length}));
    console.log('Injected decoder fault',fault,result);
    if(fault==='wrong')assert.deepEqual(result,{decoders:2,visible:0,errors:1});
    else assert.deepEqual(result,{decoders:2,visible:6,errors:0});
    if(fault==='cancel')assert.equal(await page.locator('.markers button').nth(1).getAttribute('aria-pressed'),'true');
    await page.close();
  }
}finally{await browser.close();}
