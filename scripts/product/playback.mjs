// Real file, offline player. No browser profile, source upload or external address.
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const file='artifacts/product/ANDAAZ-product.mp4';
const id=createHash('sha256').update(readFileSync(file)).digest('hex');
const expected=JSON.parse(readFileSync('docs/evaluation/product/film.json'));
assert.equal(id,expected.media['ANDAAZ-product.mp4']);
const browser=await chromium.launch(process.platform==='win32'
  ? {channel:'msedge',chromiumSandbox:true,headless:true,timeout:15000}
  : {headless:true,timeout:15000});
try {
  const page=await browser.newPage({offline:true,viewport:{width:1280,height:720}});
  page.setDefaultTimeout(10000);
  await page.setContent('<input type="file" hidden><video muted style="width:100%;display:block"></video>');
  await page.setInputFiles('input',file);
  const meta=await page.evaluate(async()=>{
    const video=document.querySelector('video');
    video.src=URL.createObjectURL(document.querySelector('input').files[0]);
    await video.play();
    return [video.videoWidth,video.videoHeight,video.duration];
  });
  assert.deepEqual(meta,[1920,1080,173.2]);
  const times=[0,17,31,37,44,54,62,65,72,82,94,99,107,111,115,122,135,141,153,166];
  for(const time of times){
    await page.locator('video').evaluate((v,t)=>{v.currentTime=t;},time);
    await page.waitForFunction(t=>{
      const v=document.querySelector('video');
      return v.readyState>=2 && !v.error && !v.seeking && !v.paused && v.currentTime>t+.3 && v.currentTime<t+1.8;
    },time);
  }
  // Traverse the whole cut in order as a second playback and buffering check.
  const decoded=await page.evaluate(async()=>{
    const v=document.querySelector('video');
    v.currentTime=0;
    v.playbackRate=4;
    const seen=new Set();
    const interval=setInterval(()=>seen.add(Math.floor(v.currentTime/5)),120);
    try {
      await new Promise((resolve,reject)=>{
        v.onended=resolve;
        v.onerror=()=>reject(Error('playback failed'));
        setTimeout(()=>reject(Error('playback timed out')),95000);
      });
    } finally { clearInterval(interval); }
    return {windows:seen.size,ended:v.ended,time:v.currentTime};
  });
  assert.ok(decoded.ended && decoded.windows===35 && decoded.time>=173.19);
  console.log(process.platform==='win32'?'Windows Edge':'Chromium',browser.version(),meta.join(' / '));
  console.log('Offline playback advanced at',times.length,'seeks and ended after a 4x pass through all 35 five-second windows.');
  console.log('Product MP4 SHA-256',id);
} finally { await browser.close(); }
