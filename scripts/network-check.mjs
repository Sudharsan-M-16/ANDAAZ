// Check actual exported references and every source jump in the local development shelf.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {chromium} from '../frontend/node_modules/playwright/index.mjs';
import {bound,validateCatalog} from '../frontend/src/books/catalog.ts';
import {indexBooks} from '../frontend/src/books/retrieval.ts';
import {connections,network,sharedPhrases} from '../frontend/src/books/network.ts';

const file=process.argv[2],raw=readFileSync(file),hash=createHash('sha256').update(raw).digest('hex');
assert.equal(file,'artifacts/ultimate/books/library-'+hash+'.html');
const data=JSON.parse(Buffer.from(raw.toString().split('id="books">')[1].split('</script>')[0],'base64'));
const {chapters}=await validateCatalog(data);
const ix=indexBooks(chapters),graph=network(ix),pairs=sharedPhrases(graph);
assert.deepEqual([chapters.length,graph.lines.length,graph.terms.length,ix.relationships.length,pairs.length],[3,45,52,68,23]);
for(const p of pairs){
  assert(p.witnesses.every(r=>bound(chapters,r)));
  const original=ix.relationships.find(q=>q.ingredient===p.ingredient&&q.technique===p.technique);
  assert(p.witnesses.every(r=>original.witnesses.some(w=>w.book===r.book&&w.line===r.line)));
}
let spans=0;
for(const t of graph.terms){
  const link=connections(graph,t.id);
  const expected=ix.rows.filter(r=>r.terms.some(k=>t.key===k.key&&k.role===t.role));
  assert.deepEqual(link.lines.map(l=>[l.quote.book,l.quote.line]),expected.map(r=>[r.book,r.line]));
  spans+=expected.flatMap(r=>r.terms.filter(k=>t.key===k.key&&k.role===t.role)).length;
}
assert.equal(spans,100);
assert.deepEqual([pairs,ix.relationships].map(edges=>edges.flatMap(p=>p.witnesses).length),[24,70]);
console.log('3 sources · 45 lines · 52 terms · 100 occurrences retained · phrase pairs 23 with 24 witnesses, broad 68 with 70');
const browser=await chromium.launch();
try{
  for(const width of [360,1280]){
    const p=await browser.newPage({offline:true,viewport:{width,height:900}});
    const errors=[];
    p.setDefaultTimeout(12000);
    p.on('pageerror',e=>errors.push(e.name));
    p.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push('http')});
    await p.addInitScript({path:'frontend/node_modules/axe-core/axe.min.js'});
    await p.goto(pathToFileURL(file).href);
    const explore=p.getByRole('button',{name:'Explore connections'});
    await explore.press('Enter');
    const panel=p.getByRole('region',{name:'Culinary connections'});
    const filter=panel.getByLabel('Filter terms');
    const focus=panel.getByLabel('Indexed term');
    const reset=panel.getByRole('button',{name:'All mentions'});
    await filter.fill('பூண்டு');
    assert.equal(await focus.inputValue(),'ingredient:garlic');
    assert.equal(await panel.locator('.quoteLink').count(),2);
    await panel.getByRole('button',{name:'chop · 1'}).press('Enter');
    assert.equal(await panel.locator('.quoteLink').count(),1);
    assert.equal(await panel.locator('.quoteLink mark').count(),2);
    assert.deepEqual(await panel.locator('mark').allTextContents(),['chopped','garlic']);
    const issues=await p.evaluate(async()=>{
      const report=await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}});
      return report.violations.map(x=>[x.id,x.nodes[0].target]);
    });
    assert.deepEqual(issues,[]);
    await reset.press('Enter');
    await filter.fill('');
    const nav=panel.getByRole('button',{name:'Sensory cues'});
    await nav.press('Enter');
    await focus.selectOption('sense:tender');
    await panel.getByRole('button',{name:'eggplant · 1'}).press('Enter');
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await panel.screenshot({path:'artifacts/ultimate/books/network-'+width+'.png'});
    await panel.locator('.quoteLink').first().press('Enter');
    await p.waitForFunction(ms=>{
      const v=document.querySelector('.viewer video');
      return v&&v.readyState>=2&&!v.seeking&&Math.abs(v.currentTime*1000-ms)<2;
    },chapters[1].quotes[12].line.start_ms);
    await p.locator('.back').press('Enter');
    assert(await panel.locator('.quoteLink').first().evaluate(b=>document.activeElement===b));
    await panel.getByText('Keep a copy of all connections').press('Enter');
    const event=p.waitForEvent('download');
    await panel.getByRole('button',{name:'Save connections JSON'}).press('Enter');
    const download=await event;
    assert.equal(download.suggestedFilename(),'andaaz-connections.json');
    const book=JSON.parse(readFileSync(await download.path()));
    await download.delete();
    assert.equal(book.version,'culinary-mentions-1');
    assert.equal(book.private,true);
    assert.deepEqual(book.recordings,chapters.map(({origin,speech},book)=>({origin,speech,book})));
    assert.deepEqual(book.terms,graph.terms);
    assert.equal(book.mentions.length,spans);
    assert.equal(book.contains.length,45);
    assert(book.contains.every(c=>bound(chapters,c.quote)&&(!c.prior||bound(chapters,c.prior))));
    assert(book.mentions.every(m=>bound(chapters,m.span)&&m.at_ms>=m.span.start_ms&&m.at_ms<m.span.end_ms));
    let checked=0;
    for(const [role,name] of [['ingredient','Ingredients'],['technique','Techniques'],['sense','Sensory cues']]){
      await panel.getByRole('button',{name,exact:true}).press('Enter');
      for(const term of graph.terms.filter(t=>t.role===role)){
        await focus.selectOption(term.id);
        const refs=connections(graph,term.id).lines;
        const links=panel.locator('.quoteLink');
        assert.equal(await links.count(),Math.min(8,refs.length));
        const text=await links.allTextContents();
        assert(text.every((s,i)=>s.includes(refs[i].quote.text)));
        checked++;
      }
    }
    assert.equal(checked,52);
    await panel.getByRole('combobox',{name:'Recording',exact:true}).selectOption('0');
    await filter.fill('नमक');
    await panel.getByText(/No terms in this view/).waitFor();
    await p.getByRole('button',{name:'Compare recipes'}).press('Enter');
    const jumps=p.locator('.comparison .edge button');
    const local=await jumps.count();
    await p.getByRole('button',{name:'Include whole-line connections'}).press('Enter');
    const broad=await jumps.count();
    assert(broad>local);
    assert.deepEqual(errors,[]);
    console.log(width+' px · 52/52 terms browsed · 100/100 bound JSON mentions · exact sensory jump, keyboard return, Tamil alias, filtering, broader scope and axe passed');
    await p.close();
  }
} finally{await browser.close()}
