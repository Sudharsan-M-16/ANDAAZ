// Only the registered private development draft in an offline browser.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const file=process.argv[2];
assert.match(file,/^data\/jobs\/books\/library-[a-f0-9]{64}\.html$/);
const browser=await chromium.launch();
try{
  const page=await browser.newPage({offline:true,viewport:{width:360,height:800}});
  page.setDefaultTimeout(9000);
  const requests=[];
  page.on('request',r=>{if(/^https?:/i.test(r.url())) requests.push(r.resourceType());});
  await page.goto(pathToFileURL(file).href);
  const card=page.locator('.cover');
  await card.waitFor();
  assert.match(await card.innerText(),/UNREVIEWED ASR DRAFT/i);
  await card.press('Enter');
  const box=page.locator('.sourceQuote');
  await box.waitFor();
  assert.match(await box.innerText(),/measurements need human review/i);
  assert.equal(await box.locator('.context strong').count(),0);
  await box.locator('summary').click();
  const last=box.locator('.wordLinks button').last();
  const clock=await last.getAttribute('title');
  assert.match(clock,/^\d+:\d\d\.\d{3}$/);
  const [minute,second]=clock.split(':').map(Number);
  await last.press('Enter');
  await page.waitForFunction(t=>Math.abs(document.querySelector('.viewer video').currentTime-t)<0.009,minute*60+second);
  const input=page.getByRole('textbox',{name:'Question about this recording'});
  await input.fill('Where is pasta mentioned?');
  await input.press('Enter');
  await page.locator('.questions .answer blockquote').last().waitFor();
  assert.match(await page.locator('.questions .answer blockquote').last().textContent(),/pasta/i);
  await input.fill('How much pasta?');
  await input.press('Enter');
  await page.getByText(/Unreviewed speech.*Check the audio|recording does not establish/i).first().waitFor();
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),360);
  assert.deepEqual(requests,[]);
  console.log('Offline 360px · draft attribution, word seek, quantity refusal, no external requests');
} finally {await browser.close();}
