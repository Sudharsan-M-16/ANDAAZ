// Offline development reader. Exhaust every bound word, action, line and page.
import assert from 'node:assert/strict';
import {check,landed,offline} from './product/reader.mjs';

const slice=(text,begin,end)=>Array.from(text).slice(begin,end).join('');
const clock=ms=>Math.floor(ms/60000)+':'+String(Math.floor(ms/1000)%60).padStart(2,'0')+
  '.'+String(ms%1000).padStart(3,'0');

async function pageThrough(p,last){
  const button=p.locator('.pages button').nth(last?1:0);
  assert.ok(await button.isEnabled());
  await button.press('Enter');
  await p.waitForFunction(()=>document.activeElement===document.querySelector('.steps button'),null,{timeout:2500});
  const row=p.locator('.steps button').first();
  assert.equal(await row.evaluate(b=>b.getBoundingClientRect().top >= 0&&b.getBoundingClientRect().top<innerHeight),true);
}

async function traverse(p,size,visit){
  const list=p.locator('.steps button');
  const batches=Math.ceil(size/9);
  for(let j=0;j<batches;j++){
    if (j) await pageThrough(p,true);
    if (batches>1){
      assert.equal(await p.locator('.pages span').innerText(),(j+1)+' / '+batches);
      assert.equal(await p.locator('.pages button').first().isDisabled(),j===0);
      assert.equal(await p.locator('.pages button').last().isDisabled(),j===batches-1);
    }else assert.equal(await p.locator('.pages').count(),0);
    const length=Math.min(9,size-9*j);
    assert.equal(await list.count(),length);
    for(let k=0;k<length;k++){
      const entry=list.nth(k);
      await entry.press('Enter');
      await visit(entry,j*9+k);
      assert.equal(await entry.getAttribute('aria-pressed'),'true');
    }
    if(j===batches-1)await check(p);
  }
  for(let j=batches-1;j>0;j--) await pageThrough(p,false);
}

await offline(process.argv[2],async(p,width,chapters)=>{
  const src=p.locator('.sourceQuote');
  let words=0,lines=0,actions=0,after=0;
  for (const [index,ch] of chapters.entries()){
    await p.locator('.cover').nth(index).press('Enter');
    const items=ch.navigation.items;
    await src.waitFor();
    await p.locator('.tabs button').first().press('Enter');
    await traverse(p,items.length,async(row,i)=>{
      const event=items[i].event;
      assert.equal(await row.locator('b').textContent(),event.term);
      await landed(p,Math.max(0,event.at_ms-2000));
      assert.equal(await src.locator('mark').textContent(),event.term);
      assert.equal(await src.locator('blockquote').textContent(),ch.quotes[event.line].line.text);
      assert.equal(await p.locator('.markers button').nth(i).getAttribute('aria-pressed'),'true');
      actions++;
      if(i>=9)after++;
    });
    await p.locator('.markers button').first().press('Enter');
    await p.locator('.tabs button').nth(1).press('Enter');
    while(await p.locator('.pages button').count()&&await p.locator('.pages button').first().isEnabled()){
      await pageThrough(p,false);
    }
    await traverse(p,ch.quotes.length,async(row,i)=>{
      const quote=ch.quotes[i];
      await landed(p,quote.line.start_ms);
      assert.equal(await row.locator('span').last().textContent(),quote.line.text);
      assert.equal(await src.locator('blockquote').textContent(),quote.line.text);
      lines++;
      if (!quote.words.length){
        assert.equal(await src.locator('.wordLinks').count(),0);
        return;
      }
      if(!(await src.locator('details').evaluate(e=>e.open)))await src.locator('summary').press('Enter');
      const marker=src.locator('.wordLinks button');
      assert.equal(await marker.count(),quote.words.length);
      assert.equal(await src.locator('.wordLinks').textContent(),quote.line.text);
      for (const [n,w] of quote.words.entries()){
        const b=marker.nth(n);
        const label=slice(quote.line.text,w.begin,w.finish);
        assert.equal(await b.textContent(),label);
        assert.equal(await b.getAttribute('aria-label'),label+' at '+clock(w.at_ms));
        await b.press('Enter');
        await landed(p,w.at_ms);
        assert.ok(await b.evaluate(el=>el===document.activeElement&&document.querySelector('video[controls]').paused));
        words++;
      }
    });
    await p.locator('.back').press('Enter');
    await p.locator('.cover').first().waitFor();
    console.log(width,'recording',index+1,'cumulative words',words,'actions',actions,'lines',lines);
  }
  assert.deepEqual([words,lines,actions,after],[642,45,43,16]);
  console.log(width,'all verified, actions after first pages',after);
});
