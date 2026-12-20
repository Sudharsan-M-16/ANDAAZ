// Only the two composed FLEURS drafts. Never print recognized text.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const [file,language,starts]=process.argv.slice(2);
assert.match(file,/^data\/jobs\/books\/library-[a-f0-9]{64}\.html$/);
assert.match(language,/^(?:ta|hi)$/);
const times=starts.split(',').map(Number);
assert.ok(times.length>=3 && times.every(t=>Number.isInteger(t)&&t>=0&&t<180000));

const browser=await chromium.launch();
try{
  for(const width of [360,1280]){
    const page=await browser.newPage({offline:true,viewport:{width,height:800}});
    page.setDefaultTimeout(6000);
    const errors=[];
    page.on('pageerror',()=>errors.push('error'));
    page.on('request',r=>{if(/^https?:/i.test(r.url())) errors.push('external');});
    await page.goto(pathToFileURL(file).href);
    const card=page.locator('.cover');
    await card.waitFor();
    assert.ok(/unreviewed ASR draft/i.test(await card.innerText()));
    await card.press('Enter');
    await page.locator('.tabs').getByText('Transcript',{exact:true}).click();
    const box=page.locator('.sourceQuote');
    let i=0;
    for(;;){
      const rows=page.locator('.steps .row');
      await rows.first().waitFor();
      for(const row of await rows.all()){
        assert.ok(i<times.length);
        assert.equal(await row.locator('span[lang]').getAttribute('lang'),language);
        await row.press('Enter');
        await page.waitForFunction(t=>Math.abs(document.querySelector('.viewer video').currentTime-t)<.01,times[i]/1000);
        assert.ok(/Measurements need human review/i.test(await box.innerText()));
        assert.ok(/Timing available for the whole line only/i.test(await box.innerText()));
        assert.equal(await box.locator('.wordLinks button,.measureLink').count(),0);
        i++;
      }
      const next=page.locator('.pages button').last();
      if(!(await next.count())||await next.isDisabled())break;
      await next.click();
    }
    assert.equal(i,times.length);
    const input=page.getByRole('textbox',{name:'Question about this recording'});
    await input.fill('How much ghee?');
    await input.press('Enter');
    await page.getByText(/Unreviewed speech.*Check the audio|recording does not establish/i).first().waitFor();
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
    assert.deepEqual(errors,[]);
    console.log(language,width,'px',i,'line seeks · unreviewed draft · measurement refused · no external requests');
    await page.close();
  }
}finally{await browser.close();}
