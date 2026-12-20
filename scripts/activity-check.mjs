// Offline movement and bracket inspection only on the registered development clips.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile,writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const file=process.argv[2];
assert.match(file,/^artifacts\/ultimate\/books\/library-[0-9a-f]{64}\.html$/);
const html=await readFile(file);
assert.equal(file,'artifacts/ultimate/books/library-'+sha(html)+'.html');
const start=html.indexOf('id="books">')+'id="books">'.length;
const shelf=JSON.parse(Buffer.from(html.subarray(start,html.indexOf('</script>',start)).toString(),'base64'));
const source=await readFile('docs/evaluation/product/motion-schedule.json');
assert.equal(sha(source),'f82441ebbf2ea597bd7a43567aa68491bd0ec1df01638757df8e0c33ebdc7435');
const clips=Object.values(JSON.parse(source).recordings);
assert.equal(shelf.version,'private-books-2');
assert.equal(shelf.chapters.length,clips.length);
const browser=await chromium.launch();
const failures=[];
const url=pathToFileURL(file).href;
const active='.stripGrid',near='.near .picks';

async function verify(page,selector,times,line){
  await page.waitForFunction(({selector,n})=>document.querySelector('[role="alert"]')||
    [...document.querySelectorAll(selector+' img')].filter(img=>img.complete&&img.naturalWidth===640).length===n,
    {selector,n:times.length});
  if(await page.locator('[role="alert"]').count()){
    console.error('Decode failed',selector,times,await page.locator(selector+' img').count(),
      await page.locator('[role="alert"]').allTextContents());
    throw Error("Unverified frame");
  }
  const entries=await page.locator(selector+' button').evaluateAll(nodes=>nodes.map(node=>[
    Number(node.dataset.ms),node.getAttribute('aria-label').includes('outside speech')]));
  assert.deepEqual(entries,times.map(t=>[t,t<line.start_ms||t>=line.end_ms]));
}
async function choose(page,selector,t){
  const btn=page.locator(selector+' button[data-ms="'+t+'"]');
  await btn.press('Enter');
  await page.waitForFunction(t=>{
    const v=document.querySelector('.viewer video');
    return v.paused&&!v.seeking&&v.readyState>=2&&Math.abs(1000*v.currentTime-t)<2;
  },t);
  assert.equal(await btn.getAttribute('aria-pressed'),'true');
}
try{
  for(const width of [1366,360]){
    const page=await browser.newPage({offline:true,viewport:{width,height:900},reducedMotion:'reduce'});
    page.setDefaultTimeout(12000);
    page.on('pageerror',e=>failures.push(e.name));
    page.on('request',r=>{if(/^https?:/i.test(r.url()))failures.push('network request');});
    await page.addInitScript({path:'frontend/node_modules/axe-core/axe.min.js'});
    await page.goto(url);
    let operations=0,original=0,moving=0,neighbors=0,seeks=0;
    for(const [i,clip] of clips.entries()){
      const ch=shelf.chapters[i];
      assert.equal(ch.origin.proxy,clip.proxy);
      assert.equal(ch.activity.version,'image-change-1');
      assert.equal(ch.activity.pixels.length,clip.count);
      await page.locator('.cover').nth(i).press('Enter');
      await page.locator('.viewer video').waitFor();
      assert.equal(await page.locator('#title').innerText(),ch.origin.title);
      for(const [j,expected] of clip.rows.entries()){
        const op=ch.navigation.items[j];
        assert.equal(expected.word,op.event.word);
        assert.deepEqual(op.window.times,expected.arms.adaptive.times);
        assert.deepEqual(ch.activity.positions[j],expected.arms.activity.times);
        if(width<500&&j!==0&&j!==clip.rows.length-1)continue;
        const line=ch.quotes[op.event.line].line;
        await page.locator('.markers button').nth(j).press('Enter');
        await verify(page,active,op.window.times,line);
        original+=op.window.times.length;
        operations++;
        const views=page.locator('.chooseViews button');
        const inspect=async (t)=>{
          await choose(page,active,t);seeks++;
          const adjacent=[t-375,t,t+375].filter(x=>x>=op.window.start_ms&&x<op.window.stop_ms);
          await verify(page,near,adjacent,line);
          neighbors+=adjacent.length;
          for(const pt of adjacent){await choose(page,near,pt);seeks++;}
          assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
        };
        // Inspect the first original position with a distinct in-interval neighbor,
        // plus both boundaries of each recording. No model requests.
        const specific=expected.arms['adaptive-replay'].exact.filter(x=>!op.window.times.includes(x));
        const focus=op.window.times.find(t=>specific.some(x=>Math.abs(x-t)===375));
        if(focus!==undefined||j===0||j===clip.rows.length-1)
          await inspect(focus??op.window.times.at(j===0?0:-1));
        await views.last().press('Enter');
        await verify(page,active,ch.activity.positions[j],line);
        assert.equal(await page.locator('.near').count(),0);
        moving+=ch.activity.positions[j].length;
        if(j===0||j===clip.rows.length-1){
          await inspect(ch.activity.positions[j][2]);
          if(i===0&&j===0){
            const violations=await page.evaluate(async()=>{
              const results=await window.axe.run(document.querySelector('.strip'),{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}});
              return results.violations.map(r=>r.id);
            });
            assert.deepEqual(violations,[]);
            const screenshot=await page.locator('.strip').screenshot();
            const path='artifacts/ultimate/books/moments-'+width+'-'+sha(screenshot)+'.png';
            await writeFile(path,screenshot,{mode:0o600,flag:'wx'}).catch(async e=>{
              if(e.code!=='EEXIST'||sha(await readFile(path))!==sha(screenshot))throw e;
            });
            console.log('Inspection',width,sha(screenshot));
          }
          await views.first().press('Enter');
          await verify(page,active,op.window.times,line);
        }
      }
      await page.locator('.back').press('Enter');
    }
    assert.equal(operations,width>500?43:6);
    console.log(width,'px, mentions',operations,'time',original,'activity',moving,'bracket images',neighbors,'keyboard seeks',seeks);
    await page.close();
  }
  assert.deepEqual(failures,[]);
  console.log('Same study schedules, verified decoder positions, outside-line labels, no axe findings in selector, no network requests. Library',sha(html));
} finally {await browser.close();}
