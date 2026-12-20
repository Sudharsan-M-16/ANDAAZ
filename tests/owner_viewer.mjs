// Only launched inside the temporary test job. No review text or file paths in receipts.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { chromium } from '../frontend/node_modules/playwright/index.mjs';
import { AxeBuilder } from '../frontend/node_modules/@axe-core/playwright/dist/index.mjs';

const [plain,confirmed,withdrawn] = process.argv.slice(2);
const browser = await chromium.launch();
const failures=[];
try {
  for(const width of [320,1366]){
    const context=await browser.newContext({ viewport:{width,height:860},reducedMotion:'reduce' });
    const page=await context.newPage();
    await page.route(/^https?:/,route=>{ failures.push('network'); return route.abort(); });
    page.on('pageerror',()=>failures.push('page error'));
    page.setDefaultTimeout(6000);
    let reference;
    for(const [i,copy] of [plain,confirmed,withdrawn].entries()){
      await page.goto(pathToFileURL(copy).href);
      await page.locator('.privateNote').waitFor();
      await page.locator('.cueButton').nth(2).press('Enter');
      await page.locator('.cueButton[aria-current=true]').waitFor();
      const words=await page.locator('blockquote').innerText();
      reference ??= words;
      assert.ok(words===reference && !words.includes('1.25') && words.toLowerCase().includes('tomato'));
      assert.match(await page.locator('.unknown').innerText(),/Amount unknown/);
      const view=await page.evaluate(()=>{
        const data=JSON.parse(document.getElementById('payload').textContent);
        return data['review.json']?atob(data['review.json']):'';
      });
      assert.doesNotMatch(view,/TEST_PRIVATE|TEST_ONLY|request_id|reviewer|reason|created_at/);
      const panel=page.getByRole('region',{name:'Private owner decision'});
      if (i===0) {
        assert.equal(view,'');
        assert.equal(await panel.count(),0);
        await page.getByRole('button',{name:'Transcript',exact:true}).press('Enter');
        const filter=page.getByRole('checkbox',{name:/Lines with amounts/});
        const quotes=page.locator('.transcript .literal');
        const original=await quotes.allTextContents();
        await filter.press('Space');
        assert.deepEqual(await quotes.allTextContents(),[original[0],original[1],original[6]]);
        assert.equal(await page.locator('.literal mark').count(),3);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        for (const [j,ordinal] of [0,1,6].entries()){
          await page.locator('.transcript button').nth(j).press('Enter');
          await page.waitForFunction(index=>{
            const raw=JSON.parse(document.getElementById('payload').textContent);
            const result=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(raw['result.json']),c=>c.charCodeAt(0))));
            const line=result.transcript.utterances[index];
            const video=document.querySelector('video');
            return video && !video.paused && !video.seeking && video.currentTime*1000>=line.start_ms-2 &&
              video.currentTime*1000<line.start_ms+1000 && document.querySelector('blockquote')?.textContent==='“'+line.text+'”';
          },ordinal);
          await page.locator('video').evaluate(v=>v.pause());
        }
        const search=page.getByRole('searchbox');
        await search.fill('word-missing-in-clip');
        assert.equal(await quotes.count(),0);
        await page.getByRole('button',{name:'Clear search'}).press('Enter');
        assert.equal(await quotes.count(),3);
        await filter.press('Space');
        assert.deepEqual(await quotes.allTextContents(),original);
        console.log(width,'px · 3 complete measurement lines, including an uncued line · keyboard playback and filter reset');
      } else {
        await panel.waitFor();
        assert.ok(view && JSON.parse(view).revision===i);
        assert.ok((await panel.textContent()).includes('revision '+i));
        assert.equal((await panel.textContent()).includes('1.25 cup'),i===1);
        assert.equal(view.includes('1.25'),i===1);
        assert.match(await panel.innerText(), i===1 ? /User-confirmed/i : /Owner left amount unknown/i);
        if(i===1) {
          const { violations }=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
          assert.deepEqual(violations.filter(v=>['critical','serious'].includes(v.impact)).map(v=>v.id),[]);
        }
        await page.locator('.cueButton').nth(1).press('Space');
        await panel.waitFor({ state:'detached' });
      }
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    }
    console.log(width,'px · original, confirmed test edit and withdrawal · no serious or critical axe findings on confirmation');
    await context.close();
  }
  const file=await readFile(confirmed,'utf8');
  const broken=file.replace(/("review\.json":")([a-zA-Z])/,(_,prefix,char)=>prefix+(char==='X'?'Y':'X'));
  assert.ok(broken!==file);
  const page=await browser.newPage();
  await page.goto(pathToFileURL(plain).href);
  await page.setContent(broken);
  await page.getByRole('alert').waitFor({timeout:5000});
  assert.equal(await page.locator('video').count(),0);
  assert.deepEqual(failures,[]);
  console.log('Damaged review blocked · no HTTP requests in workflow');
} finally { await browser.close(); }
