// Private synthetic integration test only. No claim about speech recognition or source content.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const path=process.argv[2];
assert.match(path,/^data\/jobs\/books\/library-[a-f0-9]{64}\.html$/);
assert.ok(path.includes(createHash('sha256').update(await readFile(path)).digest('hex')));
const browser=await chromium.launch();
try{
  const page=await browser.newPage({offline:true,viewport:{width:360,height:820}});
  page.setDefaultTimeout(6500);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.name));
  page.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push('network');});
  await page.goto(pathToFileURL(path).href);
  await page.locator('.cover').first().press('Enter');
  await page.locator('#title').waitFor();
  assert.equal(await page.locator('#title').innerText(),'Only for tests');
  const question=page.getByRole('textbox',{name:'Question about this recording'});
  for(const [food,measure] of [['milk','இரண்டு கப்'],['sugar','one spoon']]){
    await question.fill('How much '+food+'?');await question.press('Enter');
    assert.equal(await page.locator('.answer strong').innerText(),measure);
    await page.locator('.answer button').press('Enter');
    assert.equal(await page.locator('.measureLink').count(),2);
    await page.locator('.measureLink',{hasText:measure}).press('Enter');
    await page.waitForFunction(()=>Math.abs(document.querySelector('.viewer video').currentTime-2)<0.002);
  }
  await question.fill('How much salt?');await question.press('Enter');
  await page.locator('.hearMentions button').press('Enter');
  await page.waitForFunction(()=>Math.abs(document.querySelector('.viewer video').currentTime-7.8)<0.002);
  assert.equal(await page.locator('.measureLink,.answer').count(),0);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),360);
  const pending=page.waitForEvent('download');
  await page.getByRole('button',{name:'Save JSON'}).press('Enter');
  const file=await pending;
  const data=JSON.parse(await readFile(await file.path(),'utf8'));
  await file.delete();
  assert.equal(data.version,'transcript-extract-2');
  assert.equal(data.private,true);
  const [first,second]=data.statements;
  assert.equal(first.stated,null);assert.equal(second.stated,null);
  assert.equal(second.multiple,undefined);
  assert.deepEqual(first.multiple.map(m=>[m.measure.text,m.ingredientRef.text]),
    [['இரண்டு கப்','பால்'],['one spoon','sugar']]);
  for(const m of first.multiple){
    assert.deepEqual(m.context,first.quote);
    for(const c of [m.ingredientRef,m.measure]){
      assert.equal(c.source,data.origin.source);
      assert.equal(c.text,Array.from(first.quote.text).slice(c.from,c.to).join(''));
    }
  }
  await page.emulateMedia({media:'print'});
  assert.equal(await page.locator('.paper').isVisible(),true);
  const printed=await page.locator('.paper').innerText();
  for (const text of ['இரண்டு கப் · பால்','one spoon · sugar','Add some salt.'])assert.ok(printed.includes(text));
  assert.deepEqual(errors,[]);
}finally{await browser.close();}
