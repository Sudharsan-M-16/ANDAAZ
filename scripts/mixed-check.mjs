// Exercise two licensed development jobs on an offline restored device.
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';
const path=process.argv[2];
assert.match(path,/^data\/jobs\/books\/library-[0-9a-f]{64}\.html$/);
const html=await readFile(path);
assert.ok(path.includes(createHash('sha256').update(html).digest('hex')));
const start=html.indexOf('id="books">')+'id="books">'.length;
const {chapters}=JSON.parse(Buffer.from(html.subarray(start,html.indexOf('</script>',start)).toString(),'base64'));
assert.deepEqual(chapters.map(c=>c.origin.kind),['ASR','DRAFT']);
assert.deepEqual(chapters.map(c=>c.origin.source),[
  '4c1dd7f9563fcea85c3e5d7f05339ef39b3a8880003965a0edadc2391f468e09',
  '138ec65a98530451a81b0f9db7af4a308d0d2fd8bedcdfcad407a4a198b86da5'
]);
const browser=await chromium.launch();
const errors=[];
try{
  for(const width of [360,1250]){
    const page=await browser.newPage({viewport:{width,height:850},offline:true});
    page.setDefaultTimeout(8000);
    page.on('pageerror',e=>errors.push(e.name));
    page.on('request',req=>{if(/^https?:/i.test(req.url()))errors.push('network');});
    await page.goto(pathToFileURL(path).href);
    await page.locator('.cover').first().waitFor();
    assert.equal(await page.locator('.cover').count(),2);
    const find=page.getByRole('searchbox',{name:'Search across recordings'});
    await find.fill('पानी');
    const matches=await page.locator('.quoteLink b').allTextContents();
    for(const ch of chapters)assert.ok(matches.some(t=>t.includes(ch.origin.title)));
    await find.fill('');
    await page.getByRole('button',{name:'Compare recipes'}).press('Enter');
    await page.getByRole('button',{name:'water',exact:true}).press('Enter');
    for(const [i,ch] of chapters.entries()){
      const first=ch.quotes.find(q=>/\bwater\b/i.test(q.line.text));
      await page.locator('.comparison .quoteLink').nth(i).press('Enter');
      await page.waitForFunction(t=>{
        const v=document.querySelector('.viewer video');
        return v&&v.readyState>=2&&!v.seeking&&Math.abs(v.currentTime*1000-t)<2;
      },first.line.start_ms);
      assert.equal(await page.locator('#title').innerText(),ch.origin.title);
      assert.equal(await page.locator('.sourceQuote blockquote').innerText(),first.line.text);
      const evidence=await page.locator('.sourceQuote').innerText();
      assert.ok(i===0?/machine transcript/i.test(evidence):/unreviewed asr draft/i.test(evidence));
      if(i===1){
        const q=page.getByRole('textbox',{name:'Question about this recording'});
        await q.fill('How much water?');await q.press('Enter');
        assert.match(await page.locator('.uncertain').innerText(),/Unreviewed speech/);
        assert.equal(await page.locator('.answer,.measureLink').count(),0);
      }
      await page.locator('footer details summary').last().press('Enter');
      assert.ok((await page.locator('.workspace footer').innerText()).includes(ch.origin.credit));
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
      await page.locator('.back').press('Enter');
    }
    console.log(width,'px, 2 restored sources found by Hindi lookup, 2 original words and timing checks, draft number rejected');
    await page.close();
  }
  assert.deepEqual(errors,[]);
}finally{await browser.close();}
