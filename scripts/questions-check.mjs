// Compare DOM answers with the registered development results, including the misses.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {check,landed,offline} from './product/reader.mjs';

const read=name=>JSON.parse(readFileSync('docs/evaluation/product/'+name+'.json'));
const {data,speech}=read('questions-results');
const legacy=read('lookup-cases').answer;
const extended=read('questions').cases;
const names=['pasta','eggplant','noodles'];

await offline(process.argv[2],async(p,width,chapters)=>{
  const panel=p.getByRole('region',{name:'Ask this recording'});
  const input=p.getByRole('textbox',{name:'Question about this recording'});
  let total=0,jumps=0,refused=0,fallbacks=0;
  const tested=new Set();
  assert.deepEqual(chapters.map(c=>c.speech),speech);
  for(const [book,ch] of chapters.entries()){
    await p.locator('.cover').nth(book).press('Enter');
    const go=async(link,line)=>{
      await link.press('Enter');
      await landed(p,ch.quotes[line].line.start_ms);
      assert.equal(await p.locator('.sourceQuote blockquote').textContent(),ch.quotes[line].line.text);
      jumps++;
    };
    await panel.locator('summary').press('Enter');
    await panel.locator('.templates button').first().press('Enter');
    assert((await input.inputValue()).startsWith('What did they say about '));
    await panel.locator('summary').press('Enter');
    for(const [group,inputs] of [[data.extended,extended],[data.legacy,legacy]]){
      for(const row of group.revision.cases.filter(r=>r.source===names[book])){
        const query=inputs[row.id][1];
        await input.fill(query);
        assert.equal(await panel.locator('.answer,.passages,.uncertain').count(),0);
        await input.press('Enter');
        const {intent,lines,details,anchor,refs}=row;
        if(!tested.has(intent)){
          await check(p);
          tested.add(intent);
        }
        if(intent==='unknown'){
          assert(await panel.locator('.uncertain').isVisible());
          assert.equal(await panel.locator('.answer,.passages').count(),0);
          const links=panel.locator('.hearMentions button');
          assert.equal(await links.count(),row.secondary);
          for(const [j,[line]] of refs.entries()){
            await go(links.nth(j),line);
            fallbacks++;
          }
          refused++;
        }else if(intent==='location'||intent==='stated'){
          const answer=panel.locator('.answer');
          if(intent==='stated')assert.equal(await answer.locator('strong').textContent(),details[0]);
          assert.equal(await answer.locator('blockquote').last().textContent(),'“'+ch.quotes[lines[0]].line.text+'”');
          await go(answer.locator('button').last(),lines[0]);
        }else{
          const result=panel.locator('.passages .resultLine');
          const ids=anchor===undefined?lines:lines.concat(anchor);
          assert.equal(await result.count(),ids.length);
          const marks=await result.locator('mark').allTextContents();
          if(anchor===undefined)assert.deepEqual(marks,details);
          else assert(marks.length>0);
          for(const [j,line] of ids.entries()){
            const link=result.nth(j);
            assert.equal(await link.locator(':scope > span').textContent(),ch.quotes[line].line.text);
            await go(link,line);
          }
          for(const link of await panel.locator('.passages .quoteLink:not(.resultLine)').all()){
            const text=await link.locator('span').textContent();
            const line=ids.find(n=>n>0&&ch.quotes[n-1].line.text===text);
            assert(line>0);
            await go(link,line-1);
          }
        }
        assert.equal(await input.inputValue(),query);
        total++;
      }
    }
    await p.locator('.back').press('Enter');
  }
  assert.deepEqual([total,refused,fallbacks,tested.size],[88,45,12,9]);
  console.log(width+' px · '+total+'/88 rendered as scored, '+refused+' refusals, '+jumps+' source jumps including '+fallbacks+' fallback links. Offline keyboard and axe passed.');
});
