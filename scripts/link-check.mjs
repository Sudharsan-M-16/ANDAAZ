// Previously graded English development excerpt, offline. Leave originals untouched.
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const path=process.argv[2];
const html=await readFile(path);
assert.equal(path,'artifacts/ultimate/linked/library-'+createHash('sha256').update(html).digest('hex')+'.html');
const start=html.indexOf('id="books">')+'id="books">'.length;
const {chapters:[chapter]}=JSON.parse(Buffer.from(html.subarray(start,html.indexOf('</script>',start)).toString(),'base64'));
assert.equal(chapter.origin.kind,'DRAFT');
const linked=chapter.navigation.items.flatMap((o,i)=>o.context_line!==undefined?[{...o,i}]:[]);
assert.equal(linked.length,4);
const browser=await chromium.launch();
try{
  for(const width of [360,1280]){
    const page=await browser.newPage({offline:true,viewport:{width,height:840}});
    page.setDefaultTimeout(7000);
    const errors=[];
    page.on('pageerror',e=>errors.push(e.name));
    page.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push('request');});
    await page.goto(pathToFileURL(path).href);
    await page.locator('.cover').press('Enter');
    const box=page.locator('.sourceQuote');
    const player=page.locator('.viewer video');
    await page.waitForFunction(()=>document.querySelector('.viewer video')?.readyState>=2);
    for(const {i,event:e,context_line:c} of linked){
      await page.locator('.markers button').nth(i).press('Enter');
      const line=chapter.quotes[e.line].line;
      assert.equal(await box.locator('mark').textContent(),e.term);
      assert.equal(await box.locator('blockquote').textContent(),line.text);
      if(c!==e.line){
        const prior=chapter.quotes[c].line;
        assert.equal(await box.locator('.preceding p').textContent(),prior.text);
        await box.locator('.preceding button').press('Enter');
        await page.waitForFunction(t=>Math.abs(document.querySelector('.viewer video').currentTime*1000-t)<10,prior.start_ms);
      }
      assert.ok(await player.evaluate(v=>v.paused));
    }
    const item=linked.find(o=>o.scope==='non_use');
    assert.equal(item.i,linked.at(-1).i);
    const previous=chapter.quotes[item.context_line].line;
    const line=chapter.quotes[item.event.line].line;
    await page.getByRole('button',{name:'Follow along'}).press('Enter');
    const follow=page.locator('.follow');
    assert.equal(await follow.locator('blockquote').textContent(),previous.text+line.text);
    await follow.getByRole('button',{name:'Replay both lines'}).press('Enter');
    await page.waitForFunction(t=>{
      const v=document.querySelector('.viewer video');
      return !v.paused&&v.currentTime>=t/1000&&v.currentTime<t/1000+1;
    },previous.start_ms);
    await player.evaluate(v=>v.pause());
    await page.getByRole('button',{name:'Exit follow mode'}).press('Enter');
    const input=page.getByRole('textbox',{name:'Question about this recording'});
    await input.fill('Where is oil mentioned?');
    await input.press('Enter');
    await page.locator('.answer').waitFor();
    assert.deepEqual(await page.locator('.answer blockquote').allTextContents(),['“'+previous.text+'”','“'+line.text+'”']);
    await input.fill('How much oil?');
    await input.press('Enter');
    await page.locator('.uncertain').waitFor();
    const pending=page.waitForEvent('download');
    await page.getByRole('button',{name:'Save JSON'}).press('Enter');
    const saved=await pending;
    const data=JSON.parse(await readFile(await saved.path(),'utf8'));
    assert.equal(data.version,'transcript-extract-3');
    const row=data.statements[item.event.line];
    assert.equal(row.preceding.text,previous.text);
    assert.equal(row.preceding.source,chapter.origin.source);
    assert.equal(row.preceding.line,item.context_line);
    assert.equal(row.quote.text,line.text);
    assert.equal(row.stated,null);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
    assert.deepEqual(errors,[]);
    await page.close();
    console.log(width+'px · four action anchors, three preceding lines, linked playback, two QA citations, amount refusal, JSON. No HTTP.');
  }
}finally{await browser.close();}
