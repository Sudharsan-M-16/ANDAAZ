import assert from 'node:assert/strict';
import {bound} from '../frontend/src/books/catalog.ts';
import {indexBooks} from '../frontend/src/books/retrieval.ts';
import {recipe} from '../frontend/src/books/recipe.ts';
import {check,landed,offline,saveJson,sha} from './product/reader.mjs';

const expected=[[5,11,12,15,0],[18,15,17,21,1],[22,17,5,10,0]];
await offline(process.argv[2],async(p,width,chapters)=>{
  const by=(name,scope=p)=>scope.getByRole('button',{name,exact:true});
  const guide=p.getByRole('region',{name:'Recipe guide'});
  const toggle=by('Recipe guide');
  let jumps=0,checks=0,actions=0;
  for(const [i,ch] of chapters.entries()){
    await p.locator('.cover').nth(i).press('Enter');
    await toggle.press('Enter');
    await guide.waitFor();
    const doc=await saveJson(p,by('Save guide JSON'),'andaaz-guide.json');
    assert.equal(doc.private,true);
    assert.equal(doc.version,'recording-guide-1');
    assert.deepEqual(doc,JSON.parse(JSON.stringify(recipe(indexBooks(chapters),i))));
    assert.deepEqual(doc.origin,ch.origin);
    assert.equal(doc.transcript,ch.speech);
    const {ingredients,statements,actionWords}=doc;
    const refs=ingredients.flatMap(g=>g.occurrences);
    assert.deepEqual([statements.length,actionWords.length,ingredients.length,refs.length,
      ingredients.filter(g=>g.amount.kind!=='unknown').length],expected[i]);
    assert(refs.every(r=>r.book===i&&bound(chapters,r)));
    assert.deepEqual(statements.map(s=>s.quote.text),ch.quotes.map(q=>q.line.text));
    assert.deepEqual(actionWords.map(({ref:r,scope,word,at_ms})=>{
      assert(r.book===i&&bound(chapters,r));
      return [r.line,r.text,scope,word,at_ms];
    }),ch.navigation.items.map(({event:e,scope})=>[e.line,e.term,scope,e.word,e.at_ms]));
    const rows=guide.locator('.directions li');
    assert.equal(await rows.count(),statements.length);
    assert.equal(await guide.locator('.actionWord').count(),actionWords.length);
    await check(p);
    await by('Ingredients mentioned').press('Enter');
    assert.equal(await guide.locator('.inventory li').count(),ingredients.length);
    assert.equal(await guide.getByText('Amount not established',{exact:true}).count(),ingredients.length-(i===1?1:0));
    if(i===1){
      assert.equal(await guide.locator('.sourced').textContent(),'Transcript · 1 tablespoon');
      await p.screenshot({path:'artifacts/ultimate/books/guide-'+width+'.png'});
    }
    await check(p);
    await p.emulateMedia({media:'print'});
    const paper=p.locator('.paper');
    assert.equal(await paper.locator('li').count(),ingredients.length);
    assert.equal(await paper.locator('section').count(),statements.length);
    assert((await paper.innerText()).includes(ch.speech));
    const pdf=await p.pdf({format:'A4'});
    assert.equal(pdf.subarray(0,5).toString(),'%PDF-');
    await p.emulateMedia({media:'screen'});
    const last=ingredients.at(-1);
    await guide.getByText('Read mentions',{exact:true}).last().press('Enter');
    assert.equal(await rows.count(),new Set(last.occurrences.map(o=>o.line)).size);
    const button=guide.locator('.time').first();
    await button.press('Enter');
    await landed(p,last.occurrences[0].start_ms);
    assert(await p.locator('.viewer video').evaluate(v=>document.activeElement===v));
    for(const [n,s] of statements.entries()){
      await toggle.press('Enter');
      await by('Open line '+(n+1),guide).press('Enter');
      await landed(p,s.quote.start_ms);
      assert.equal(await p.locator('.sourceQuote blockquote').textContent(),s.quote.text);
      assert.equal(await p.locator('.steps button[aria-pressed=true]').count(),1);
      if(s.preceding)assert.equal(await p.locator('.preceding p').textContent(),s.preceding.text);
      if(i===2&&n===20){
        await by('Follow along').press('Enter');
        assert.equal(await p.locator('.follow [role=status]').textContent(),'Line 21 of 22');
        await by('Next').press('Enter');
        await landed(p,statements[21].quote.start_ms);
        await by('Exit follow mode').press('Enter');
      }
      jumps++;
    }
    for(const [n,a] of actionWords.entries()){
      await toggle.press('Enter');
      await guide.locator('.actionWord').nth(n).press('Enter');
      await landed(p,a.at_ms);
      assert.equal(await p.locator('.sourceQuote mark').textContent(),a.ref.text);
      actions++;
    }
    for(const g of ingredients){
      for(const n of new Set(g.occurrences.map(c=>c.line))){
        await toggle.press('Enter');
        await by('Ingredients mentioned').press('Enter');
        await by(g.key+' · line '+(n+1),guide).press('Enter');
        await landed(p,statements[n].quote.start_ms);
        assert.equal(await p.locator('.sourceQuote blockquote').textContent(),statements[n].quote.text);
        checks++;
      }
    }
    await p.locator('.back').press('Enter');
    console.log(width+' px · source '+(i+1)+' · lines/actions/ingredients/occurrences/unambiguous '+expected[i].join('/')+' · JSON '+sha(JSON.stringify(doc)));
  }
  console.log(width+' px · '+jumps+'/45 line, '+actions+'/43 action and '+checks+' distinct ingredient-line jumps · non-action follow, 3 print PDFs, axe, keyboard and offline checks passed.');
});
