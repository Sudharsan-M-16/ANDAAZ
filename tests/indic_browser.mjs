// Only a locally generated file from the three licensed development inputs.
import {chromium} from '../frontend/node_modules/playwright/index.mjs';
import {pathToFileURL} from 'node:url';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';

const file=process.argv[2];
assert.match(file,/^artifacts\/ultimate\/books\/library-[a-f0-9]{64}\.html$/);
const bytes=await readFile(file);
assert.ok(file.endsWith(createHash('sha256').update(bytes).digest('hex')+'.html'));
const browser=await chromium.launch();
try{
  const page=await browser.newPage({viewport:{width:360,height:780},offline:true});
  const external=[];
  page.on('request',r=>{if(/^https?:/.test(r.url()))external.push(r.resourceType());});
  page.setDefaultTimeout(9000);
  await page.goto(pathToFileURL(file).href);
  await page.locator('.cover').first().waitFor();
  await page.locator('.fonts summary').press('Enter');
  assert.equal(await page.locator('.fonts pre').count(),2);
  for(const t of await page.locator('.fonts pre').allTextContents()){
    assert.match(t,/The Noto Project Authors/);
    assert.match(t,/SIL OPEN FONT LICENSE Version 1.1/);
  }
  await page.locator('.fonts summary').press('Enter');
  const views=await page.evaluate(async()=>{
    const canvas=document.createElement('canvas');
    const g=canvas.getContext('2d');
    const shapes=async(family,word)=>{
      g.font='26px '+family;
      const faces=(await document.fonts.load(g.font,word)).map(f=>f.family);
      const letters=Array.from(word,t=>{
        g.clearRect(0,0,100,45);g.fillText(t,0,30);
        return g.getImageData(0,0,100,45).data.reduce((a,v,i)=>a+i*v,0);
      });
      return {faces,unique:new Set(letters).size,visible:letters.every(Boolean)};
    };
    const words='அகதनमक';
    return [await shapes('sans-serif',words),await shapes(getComputedStyle(document.querySelector('.search input')).fontFamily,words)];
  });
  console.log('Distinct glyph rasters · system',views[0].unique,'reader',views[1].unique,'of 6');
  assert.equal(views[1].unique,6);
  assert.ok(views[1].visible);
  const search=page.getByRole('searchbox',{name:'Search across recordings'});
  for(const term of ['தேங்காய் எண்ணெய்','नारियल का तेल']){
    await search.fill(term);
    await page.locator('.results button').first().waitFor();
    assert.match(await page.locator('.results').innerText(),/coconut oil/i);
    await page.evaluate(()=>document.fonts.ready);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),360);
  }
  const shot='artifacts/ultimate/books/indic-lookup-'+createHash('sha256').update(file).digest('hex').slice(0,12)+'.png';
  await page.screenshot({path:shot,fullPage:true});
  await page.locator('.results button').first().press('Enter');
  const ask=page.getByRole('textbox',{name:'Question about this recording'});
  for(const question of ['தேங்காய் எண்ணெய் எவ்வளவு?','कितना नारियल का तेल?']){
    await ask.fill(question);await ask.press('Enter');
    await page.locator('.answer strong').waitFor();
    assert.equal(await page.locator('.answer strong').innerText(),'1 tablespoon');
    await page.locator('.answer button').press('Enter');
    assert.match(await page.locator('.sourceQuote blockquote').innerText(),/coconut oil/i);
  }
  assert.deepEqual(external,[]);
  console.log('360px offline · 2 cross-script lookups, 2 spoken citations, both licenses, zero network requests ·',shot);
} finally {await browser.close();}
