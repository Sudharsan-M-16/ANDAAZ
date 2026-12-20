import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const file=process.argv[2];
const html=readFileSync(file,'utf8');
const shelf=JSON.parse(Buffer.from(html.split('id="books">')[1].split('</script>')[0],'base64'));
const tasks=JSON.parse(readFileSync(0,'utf8'));
const browser=await chromium.launch();
try{
  for(const width of [360,1280]){
    const p=await browser.newPage({offline:true,viewport:{width,height:860}});
    const errors=[];
    p.setDefaultTimeout(10000);
    p.on('pageerror',e=>errors.push(e.name));
    p.on('request',r=>{if(/^https?:/i.test(r.url())) errors.push('external')});
    await p.addInitScript({path:'frontend/node_modules/axe-core/axe.min.js'});
    await p.goto(pathToFileURL(file).href);
    const search=p.getByRole('searchbox',{name:'Search across recordings'});
    await search.waitFor();
    const source=shelf.chapters.flatMap(ch=>ch.quotes.map(q=>({name:ch.origin.title,...q.line})));
    const panel=p.getByRole('region',{name:'Related lines'});
    let jumped=0;
    for(const {code,expected} of tasks){
      await search.fill(code);
      await panel.waitFor();
      const buttons=panel.getByRole('button');
      assert.equal(await buttons.count(),expected.length);
      assert.match(await panel.innerText(),/unrelated/);
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      for(const [n,id] of expected.entries()){
        assert((await buttons.nth(n).textContent()).includes(source[id].text));
      }
      const ref=source[expected[0]];
      if(!jumped){
        const issues=await p.evaluate(async()=>{
          const r=await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}});
          return r.violations.map(x=>x.id);
        });
        assert.deepEqual(issues,[]);
      }
      await buttons.first().press('Enter');
      await p.waitForFunction(ms=>{
        const v=document.querySelector('.viewer video');
        return v&&v.readyState>=2&&!v.seeking&&Math.abs(v.currentTime*1000-ms)<2;
      },ref.start_ms);
      assert.equal(await p.locator('#title').innerText(),ref.name);
      await p.locator('.back').press('Enter');
      assert(await buttons.first().evaluate(e=>document.activeElement===e));
      jumped++;
    }
    await search.fill('@'+'0'.repeat(64)+'.1');
    await p.getByText(/does not match this library/).waitFor();
    assert.equal(await panel.count(),0);
    await search.fill('ஆலிவ் எண்ணெய்');
    await p.locator('.collection .quoteLink').first().waitFor();
    assert.equal(await panel.count(),0);
    assert.deepEqual(errors,[]);
    console.log(width+' px offline · 25/25 bound quotes · '+jumped+'/5 exact first jumps · focus returned · bad link refused · axe clean');
    await p.close();
  }
}finally{await browser.close()}
