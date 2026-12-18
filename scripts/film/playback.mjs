// Check the actual MP4 on a blank, offline page. No owner browser profile is used.
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

const path='artifacts/submission/ANDAAZ.mp4';
const hash=createHash('sha256').update(await readFile(path)).digest('hex');
const browser=await chromium.launch(process.platform==='win32'
  ? { channel:'msedge',chromiumSandbox:true,headless:true,timeout:15000 }
  : { headless:true,timeout:15000 });
try{
  const page=await browser.newPage({offline:true,viewport:{width:1280,height:720}});
  page.setDefaultTimeout(10000);
  await page.setContent('<input type="file" hidden><video muted style="width:100%;display:block"></video>');
  await page.setInputFiles('input',path);
  const metadata=await page.evaluate(async()=>{
    const v=document.querySelector('video');
    v.src=URL.createObjectURL(document.querySelector('input').files[0]);
    await v.play();
    return [v.videoWidth,v.videoHeight,v.duration];
  });
  assert.equal(metadata[0],1920);
  assert.equal(metadata[1],1080);
  assert.ok(metadata[2]>=165 && metadata[2]<=175);
  for(const t of [0,47,98,107,111,115,133,166]){
    await page.locator('video').evaluate((video,time)=>{video.currentTime=time;},t);
    await page.waitForFunction(time=>{
      const v=document.querySelector('video');
      return !v.error&&!v.seeking&&!v.paused&&v.readyState>=2&&v.currentTime>time+.3&&v.currentTime<time+1.5;
    },t);
  }
  await page.locator('video').evaluate(v=>{v.currentTime=v.duration-1;});
  await page.waitForFunction(()=>document.querySelector('video').ended);
  console.log(process.platform==='win32'?'Windows Edge':'Chromium',browser.version(),metadata.join(' / '));
  console.log('Offline playback advanced at 8 sample times and finished at the end. MP4 SHA-256',hash);
} finally {await browser.close();}
