// Exercise only disposable local exports. Never send source text to the test log.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile,writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';
const file=process.argv[2],kind=process.argv[3],html=await readFile(file,'utf8');
const hash=data=>createHash('sha256').update(data).digest('hex');
assert.ok(['draft','isolated','synthetic','empty'].includes(kind));
assert.equal(file,'data/jobs/books/library-'+hash(html)+'.html');
function block(id) {
  const marker='id="'+id+'">';
  const start=html.indexOf(marker);
  assert.ok(start>0);
  const encoded=html.slice(start+marker.length,html.indexOf('</script>',start));
  return JSON.parse(Buffer.from(encoded,'base64'));
}
const header=block('proof'),n=header.rows.length;
assert.equal(n,kind==='synthetic'?3:kind==='empty'?0:5);
const browser=await chromium.launch();
try {
  for (const width of [360,1280]) {
    const page=await browser.newPage({offline:true,viewport:{width,height:890}});
    const errors=[];
    page.on('request',r=>{if(!/^(file|blob|data):/i.test(r.url())) errors.push('network')});
    page.on('pageerror',()=>errors.push('script'));
    page.setDefaultTimeout(14000);
    await page.addInitScript({path:new URL('../frontend/node_modules/axe-core/axe.min.js',import.meta.url).pathname});
    const opened=async path=>{
      await page.goto(pathToFileURL(path).href);
      await page.locator('main').waitFor();
      await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2);
    };
    await opened(file);
    const violations=await page.evaluate(async()=>{
      const result=await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});
      return result.violations.map(rule=>[rule.id,rule.nodes.map(n=>n.target)]);
    });
    assert.deepEqual(violations,[]);
    const verifyTime=at=>page.waitForFunction(t=>{
      const player=document.querySelector('video');
      return player.paused&&!player.seeking&&Math.abs(player.currentTime*1000-t)<3;
    },at);
    const controls=page.locator('[data-cue]');
    const withheld=kind==='isolated'?1:0;
    assert.equal(await controls.count(),n-withheld);
    assert.equal(await page.locator('[data-held]').count(),withheld);
    assert.equal(await page.locator('video').evaluate(v=>v.paused),true);
    if(kind==='empty') await page.getByText('No grounded cues were found in this excerpt.').waitFor();
    if(kind==='isolated'){
      assert.equal(header.rows[1],null);
      assert.ok(!html.includes('id="proof-2"'));
    }
    if(n&&width===360) {
      const picker=page.getByRole('combobox',{name:'Jump to cue'});
      await picker.waitFor();
      await picker.press('ArrowDown');
      const target=block(kind==='isolated'?'proof-3':'proof-2');
      await verifyTime(target.start);
      assert.equal(await picker.inputValue(),target.id);
      assert.ok(await picker.evaluate(el=>document.activeElement===el));
    }
    let views=0;
    for(let i=0;i<n;i++){
      if(header.rows[i]===null) continue;
      const row=block('proof-'+(i+1));
      const button=page.locator('[data-cue="'+row.id+'"]');
      await button.press('Enter');
      await verifyTime(row.start);
      assert.ok(await button.evaluate(e=>document.activeElement===e));
      assert.equal(await button.getAttribute('aria-pressed'),'true');
      const detail=page.locator('[data-claim="'+row.id+'"]');
      assert.equal(await detail.getAttribute('data-ref'),row.spans.join(' '));
      assert.equal(await detail.getAttribute('data-source'),row.kind);
      assert.equal(await detail.getAttribute('data-support'),row.support);
      assert.equal(await detail.getAttribute('data-reason'),row.unknowns.join(' ')||'TRANSCRIPT_SPAN');
      assert.equal(await detail.locator('[data-precision]').getAttribute('data-precision'),row.precision);
      assert.equal(await detail.locator('mark').textContent(),row.quote);
      assert.deepEqual(await detail.locator('[data-unknown]').evaluateAll(items=>items.map(el=>el.dataset.unknown)),row.unknowns);
      assert.equal(await detail.locator('[data-measure]').count(),row.amount===null?0:1);
      if(row.amount) assert.equal(await detail.locator('[data-measure]').getAttribute('data-measure'),row.amount.source_span_id);
      if(row.frames.length){
        const frames=detail.locator('[data-position]');
        assert.equal(await frames.count(),row.frames.length);
        await detail.locator('img').nth(row.frames.length-1).waitFor();
        for (const j of [0,row.frames.length-1]) {
          const view=frames.nth(j);
          assert.equal(await view.getAttribute('data-position'),row.frames[j].id);
          await view.press('Enter');
          await verifyTime(row.frames[j].at);
          views++;
        }
      }
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    }
    if(kind==='synthetic'){
      await controls.first().press('Enter');
      assert.equal(await page.locator('[data-measure]').getAttribute('data-measure'),'s0001:0-15');
      await page.getByRole('button',{name:'Play excerpt'}).press('Enter');
      await page.waitForFunction(()=>!document.querySelector('video').paused);
      await page.waitForFunction(()=>document.querySelector('video').paused);
      assert.ok(!await page.locator('main script,main [onerror]').count());
    }
    if(kind==='draft'){
      if(process.env.ANDAAZ_VIEW_CHECK==='1') {
        await controls.first().press('Enter');
        await page.locator('[data-position] img').nth(block('proof-1').frames.length-1).waitFor();
        await page.evaluate(()=>document.fonts.ready);
        await page.evaluate(()=>window.scrollTo(0,0));
        await page.screenshot({path:new URL('../artifacts/ultimate/review-'+width+'.png',import.meta.url).pathname,fullPage:true});
      }
      const tmp='browser-fault-'+width+'.html';
      await writeFile(tmp,html.replace('id="proof-2">','id="proof-2">!'),{flag:'wx',mode:0o600});
      await opened(tmp);
      assert.equal(await controls.count(),n-1);
      assert.equal(await page.locator('[data-held]').count(),1);
      assert.equal(await page.locator('[data-cue="c02"]').count(),0);
      await page.locator('[data-cue="c03"]').press('Enter');
      await verifyTime(block('proof-3').start);
      const corrupt='browser-envelope-'+width+'.html';
      await writeFile(corrupt,html.replace('data-proof="','data-proof="x'),{flag:'wx',mode:0o600});
      await page.goto(pathToFileURL(corrupt).href);
      await page.getByRole('alert').waitFor();
      assert.equal(await page.locator('video,[data-cue]').count(),0);
    }
    assert.deepEqual(errors,[]);
    await page.close();
    console.log(kind,width,n-withheld,'attributed cues',views,'candidate seeks, offline');
  }
} finally { await browser.close(); }
