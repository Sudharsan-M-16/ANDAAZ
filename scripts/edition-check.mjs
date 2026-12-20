// Read only temporary integration fixtures, in an offline browser context.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';
const file=process.argv[2];
assert.match(file,/^data\/jobs\/books\/library-[a-f0-9]{64}\.html$/);
const browser=await chromium.launch();
try{
  const page=await browser.newPage({offline:true,viewport:{width:360,height:800}});
  page.setDefaultTimeout(6500);
  await page.goto(pathToFileURL(file).href);
  await page.locator('.cover').click();
  await page.locator('.ownerReplay').waitFor();
  assert.match(await page.locator('.sourceQuote').innerText(),/OWNER NOTES/i);
  assert.equal(await page.locator('.questions').count(),0);
  assert.equal(await page.locator('.sourceQuote .context strong').count(),0);
  await page.locator('.ownerReplay').press('Enter');
  await page.waitForFunction(()=>Math.abs(document.querySelector('.viewer video').currentTime-5.5)<0.01);
  await page.locator('.sourceQuote .time').click();
  await page.waitForFunction(()=>Math.abs(document.querySelector('.viewer video').currentTime-2)<0.01);
  assert.equal(await page.locator('.ownerReplay').count(),1);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),360);
} finally {await browser.close();}
