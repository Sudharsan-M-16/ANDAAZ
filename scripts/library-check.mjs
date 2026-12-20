// No network, uploaded assets or user content in browser receipts.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile,writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {validateCatalog,leadIn} from '../frontend/src/books/catalog.ts';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';

const [, , file, mode] = process.argv;
const dev=mode==='development';
const dir=dev?'artifacts/ultimate/books/':'data/jobs/books/';
assert.ok(file.startsWith(dir));
const html=await readFile(file);
const digest=createHash('sha256').update(html).digest('hex');
assert.equal(file,dir+'library-'+digest+'.html');
const data=JSON.parse(Buffer.from(html.toString().split('id="books">')[1].split('</script>')[0],'base64'));
const {chapters}=await validateCatalog(data);
const url=pathToFileURL(file).href;
const browser=await chromium.launch();
const receipts=[];
const axe=async(page,name)=>{
  const issues=await page.evaluate(async()=>{
    const result=await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}});
    return result.violations.map(v=>[v.id,v.impact,v.nodes.length,v.nodes[0].target]);
  });
  if(issues.length)console.log('Accessibility findings',name,JSON.stringify(issues));
  assert.equal(issues.length,0);
};
async function checkWidth(page) {
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
}
async function stills(page,expected) {
  await page.waitForFunction(n=>document.querySelectorAll('.stripGrid img').length===n
    ||document.querySelector('[role="alert"]'),expected);
  assert.equal(await page.locator('.stripGrid img').count(),expected);
}
async function snapshot(page,name){
  if(!dev)return;
  const path=dir+digest.slice(0,16)+'-'+name+'.png';
  const bytes=await page.screenshot({fullPage:true,animations:'disabled'});
  await writeFile(path,bytes,{mode:0o600});
  receipts.push([name,createHash('sha256').update(bytes).digest('hex')]);
}
async function landed(page,ms){
  await page.waitForFunction(t=>{
    const v=document.querySelector('.viewer video');
    return v&&v.readyState>=2&&!v.seeking&&Math.abs(v.currentTime*1000-t)<2;
  },ms);
}
async function download(page,book) {
  const event=page.waitForEvent('download');
  await page.locator('.exports button').last().click();
  const item=await event;
  assert.equal(item.suggestedFilename(),'andaaz-excerpt.json');
  const result=JSON.parse(await readFile(await item.path(),'utf8'));
  await item.delete();
  assert.equal(result.private,true);
  const multi=result.statements.some(row=>row.multiple);
  if(dev)assert.equal(multi,false);
  const ch=chapters[book];
  assert.deepEqual(result.origin,ch.origin);
  assert.equal(result.statements.length,ch.quotes.length);
  const split=ch.quotes.flatMap((_,i)=>leadIn(ch,i)?[i]:[]);
  if(dev)assert.deepEqual(split,book===2?[20]:[]);
  assert.deepEqual(result.statements.flatMap((row,i)=>row.preceding?[i]:[]),split);
  assert.equal(result.version,ch.observations?'transcript-extract-4':split.length?'transcript-extract-3':
    multi?'transcript-extract-2':'transcript-extract-1');
  for(const [line,row] of result.statements.entries()){
    const ref=row.quote;
    assert.equal(ref.source,result.origin.source);
    assert.equal(ref.line,line);
    assert.equal(ref.text,ch.quotes[line].line.text);
    assert.equal(ref.speech,ch.speech);
    assert.equal(ref.book,book);
    if(row.preceding)assert.deepEqual(row.preceding,result.statements[line-1].quote);
    const views=ch.observations?.filter(n=>n.choice.line===line+1)??[];
    assert.deepEqual(row.ownerViews??[],views);
    if(row.multiple){
      assert.equal(row.stated,null);
      assert.ok(row.multiple.length>1);
    }
    for(const s of row.multiple??(row.stated?[row.stated]:[])){
      assert.deepEqual(s.context,ref);
      for(const part of [s.measure,s.ingredientRef]){
        assert.equal(part.line,line);
        assert.equal(part.speech,ref.speech);
        assert.equal(Array.from(ref.text).slice(part.from,part.to).join(''),part.text);
      }
    }
    for(const t of row.lookup){
      assert.equal(Array.from(ref.text).slice(t.origin.from,t.origin.to).join(''),t.origin.text);
    }
    for(const o of row.navigation){
      assert.equal(Array.from(ref.text).slice(o.event.begin,o.event.finish).join(''),o.event.term);
      assert.equal(o.event.line,line);
      assert.ok(o.window.times.every(t=>t%125===0&&t<result.origin.length_ms));
    }
  }
  return result;
}
const failures=[];
try{
 for(const width of [1350,360]){
  const page=await browser.newPage({viewport:{width,height:880},reducedMotion:'reduce',offline:true});
  page.setDefaultTimeout(8500);
  page.on('pageerror',()=>failures.push('page error'));
  page.on('console',msg=>{if(msg.type()==='error')failures.push('console error');});
  page.on('request',req=>{if(/^https?:/i.test(req.url()))failures.push('external request');});
  await page.addInitScript({path:'frontend/node_modules/axe-core/axe.min.js'});
  await page.goto(url);
  await page.locator('.cover').first().waitFor();
  await page.waitForFunction(()=>[...document.querySelectorAll('.cover video')].every(v=>v.readyState>=2));
  await checkWidth(page);
  await snapshot(page,'gallery-'+width);
  await axe(page,'gallery');
  const open=page.locator('.cover');
  if(dev){
    assert.equal(await open.count(),3);
    const find=page.getByRole('searchbox',{name:'Search across recordings'});
    await find.fill('பூண்டு');
    assert.equal(await page.locator('.collection .quoteLink').count(),2);
    await page.locator('.collection .quoteLink').last().press('Enter');
    await page.locator('.viewer video').waitFor();
    assert.equal(await page.locator('#title').innerText(),'Maldivian eggplant curry');
    await page.locator('.back').click();
    await find.fill('definitely missing');
    await page.getByText(/No matches/).waitFor();
    await find.fill('');
    await page.getByRole('button',{name:'Compare recipes'}).click();
    await page.locator('.comparison select').last().selectOption('2');
    await page.locator('.compare .pills button',{hasText:'water'}).first().click();
    assert.equal(await page.locator('.comparison .quoteLink').count(),2);
    await checkWidth(page);
    await axe(page,'comparison');
    await page.getByRole('button',{name:'Back to recordings'}).click();
  }
  let count=0,frames=0,words=0;
  const total=await open.count();
  for(let i=0;i<total;i++){
    await open.nth(i).press('Enter');
    const video=page.locator('.viewer video');
    await video.waitFor();
    await page.waitForFunction(()=>{
      const v=document.querySelector('.viewer video');
      return v.readyState>=2&&v.textTracks.length===1&&v.textTracks[0].cues?.length>0;
    });
    const result=await download(page,i);
    const steps=result.statements.flatMap(s=>s.navigation);
    assert.equal(await page.locator('.markers button').count(),steps.length);
    assert.equal(await video.evaluate(v=>v.textTracks[0].cues.length),result.statements.length);
    await checkWidth(page);
    if(i===0)await axe(page,'player');
    await page.emulateMedia({media:'print'});
    assert.ok(await page.locator('.paper').isVisible());
    assert.equal(await page.locator('.paper section').count(),result.statements.length);
    assert.equal(await page.locator('.viewer').isVisible(),false);
    await page.emulateMedia({media:'screen'});
    const matches=steps.map((_,j)=>j).filter(j=>width>800||j===steps.length-1||j===0);
    for(const j of matches){
      const op=steps[j];
      await page.locator('.markers button').nth(j).press('Enter');
      await landed(page,Math.max(0,op.event.at_ms-2000));
      assert.equal(await page.locator('.sourceQuote mark').innerText(),op.event.term);
      assert.ok(await page.locator('.markers [aria-pressed=true]').evaluate(el=>{
        const box=el.parentElement.getBoundingClientRect(), pos=el.getBoundingClientRect();
        return box.left<=pos.left+1&&pos.right<=box.right+1;
      }));
      try{await stills(page,op.window.times.length);}
      catch(error){console.error('Failed recording index',i,'action',j);throw error;}
      assert.deepEqual(await page.locator('.stripGrid button').evaluateAll(nodes=>nodes.map(n=>
        n.getAttribute('aria-label').split(' ')[1])),op.window.times.map(t=>Math.floor(t/60000)+':'+
          String(Math.floor(t/1000)%60).padStart(2,'0')+'.'+String(t%1000).padStart(3,'0')));
      count++; frames+=op.window.times.length;
    }
    if(steps.length){
      const last=steps.at(-1);
      const strip=page.locator('.stripGrid button');
      if(last.window.times.length>=3){
        for (const j of [2,0,1]){
          await strip.nth(j).click();
          await landed(page,last.window.times[j]);
        }
        assert.equal(await page.locator('.picks img').count(),3);
        await checkWidth(page);
      }
      if(steps.length>9){
        assert.equal(await page.locator('.pages span').innerText(),Math.ceil(steps.length/9)+' / '+Math.ceil(steps.length/9));
        await page.locator('.pages button').first().click();
        await page.locator('.pages button').last().click();
      }
      await page.locator('.sourceQuote summary').click();
      const w=result.statements[last.event.line].words.at(-1);
      await page.locator('.wordLinks button').last().press('Enter');
      await landed(page,w.at_ms);
      words++;
      await page.locator('.sourceQuote summary').click();
    }
    await page.locator('.tabs button').nth(1).click();
    await page.locator('.steps .row').first().click();
    if(dev){
      const related=[{'tomato paste':[3],garlic:[0],'cream cheese':[4],water:[3]},
        {water:[11],turmeric:[8]},{oil:[15,16],water:[5,6,9,11]}];
      const question=page.getByRole('textbox',{name:'Question about this recording'});
      for(const [ingredient,lines] of Object.entries(related[i])){
        await question.fill('How much '+ingredient+'?');await question.press('Enter');
        await page.locator('.uncertain').waitFor();
        assert.equal(await page.locator('.answer').count(),0);
        const links=page.locator('.hearMentions button');
        assert.equal(await links.count(),lines.length);
        for(const [k,n] of lines.entries()){
          await links.nth(k).press('Enter');
          await landed(page,result.statements[n].quote.start_ms);
          assert.equal(await page.locator('.sourceQuote blockquote').innerText(),result.statements[n].quote.text);
          assert.equal(await page.locator('.sourceQuote .measureLink').count(),0);
        }
      }
      await checkWidth(page);
      if(i===2){
        await axe(page,'uncertain');
        console.log(width,'px 8 unresolved questions with 12 working source jumps.');
      }
    }
    if(dev&&i===1){
      const question=page.getByRole('textbox',{name:'Question about this recording'});
      await question.fill('How much coconut oil?');await question.press('Enter');
      await page.locator('.answer strong').waitFor();
      assert.equal(await page.locator('.answer strong').innerText(),'1 tablespoon');
      await page.locator('.answer button').click();
      await landed(page,result.statements[3].quote.start_ms);
      await page.locator('.measureLink').press('Enter');
      const entry=result.statements[3];
      const from=entry.stated.measure.from;
      await landed(page,entry.words.find(w=>w.begin===from).at_ms);
      await stills(page,6);
      await checkWidth(page);
      await snapshot(page,'source-'+width);
      await question.fill('Is this safe?');await question.press('Enter');
      await page.locator('.uncertain').waitFor();
      assert.equal(await page.locator('.answer').count(),0);
      await page.locator('.tabs button').last().click();
      await page.locator('.ingredients button',{hasText:'turmeric'}).click();
      await page.locator('aside .quoteLink').first().click();
      await landed(page,result.statements[8].quote.start_ms);
    }
    await page.getByRole('button',{name:'Follow along'}).click();
    await page.locator('.follow').waitFor();
    if(i===0)await axe(page,'follow');
    const next=page.locator('.follow .split button').last();
    if(await next.isEnabled()){
      await next.click();await page.locator('.follow .split button').first().press('Enter');
    }
    await page.locator('.follow .primary').click();
    await page.waitForFunction(()=>!document.querySelector('.viewer video').paused);
    await video.evaluate(v=>v.pause());
    await checkWidth(page);
    await page.locator('.back').click();
  }
  console.log(width,'px',total,'clips,',count,'action jumps,',frames,'checked stills,',words,'word jumps. Offline, exports, captions, focus controls, follow, print and automated axe checks passed.');
  await page.close();
 }
 // Corrupt the catalog in memory and use the real embedded CSP and loader.
 const corrupt=await browser.newPage({offline:true});
 await corrupt.addInitScript(()=>{
   const observer=new MutationObserver(()=>{
     const host=document.querySelector('[data-seal]');
     if(host){host.dataset.seal='bad';observer.disconnect();}
   });
   observer.observe(document,{subtree:true,childList:true});
 });
 await corrupt.goto(url);
 await corrupt.getByRole('alert').waitFor({timeout:5000});
 assert.equal(await corrupt.locator('video').count(),0);
 assert.deepEqual(failures,[]);
 console.log('Damaged library rejected, no network requests or page errors.');
 if(dev)console.log('Library digest',digest,'screens',JSON.stringify(receipts));
}finally{
 await browser.close();
}
