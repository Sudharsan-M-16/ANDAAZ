import { existsSync } from 'node:fs';
import { test, expect } from '@playwright/test';

import type { Page } from '@playwright/test';
import { AxeBuilder } from '@axe-core/playwright';
import { readLesson } from '../src/lesson';

async function audit(page:Page, label:string) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  const { violations } = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
  for (const v of violations) console.log(label, v.impact, v.id, v.nodes.slice(0,4).map(n => n.target));
  expect(violations.filter(v=>v.impact==='serious' || v.impact==='critical')).toEqual([]);
  if (process.env.ANDAAZ_CAPTURE === '1') {
    await page.screenshot({ path: '../artifacts/product/' + label + '.png', fullPage:true });
  }
}

async function at(page: Page, ms: number) {
  await expect.poll(() => page.locator('.screen video').evaluate((v: HTMLVideoElement, target) =>
    v.readyState >= 2 && v.paused && !v.seeking && Math.abs(v.currentTime * 1000 - target) < 2, ms)).toBe(true);
}

if (existsSync('public/lesson/result.json')) {
  test('a line without a moment never borrows another quote or picture', async ({ page }) => {
    await page.goto('/#lesson/2');
    await expect(page.locator('blockquote')).toContainText('one cup of washed lentils');
    await page.getByRole('button', { name:'Transcript', exact:true }).click();
    await page.getByRole('list',{ name:'Timed transcript' }).getByRole('button').first().click();
    await expect(page.locator('blockquote')).toContainText('Maldivian lentil pudding',{timeout:1200});
    await expect(page.locator('.frameLink,.observation,.measures')).toHaveCount(0);
    await expect(page.locator('.tick[aria-current]')).toHaveCount(0);
    await expect(page.locator('.sr[aria-live]')).not.toContainText('Moment 2');
  });
}

if (existsSync('public/lesson/result.json') && existsSync('public/held-out/result.json')) {
  for (const width of [1366,360,320]) {
    test('locate an unindexed line, play one line and check all pairs at '+width,async ({page})=>{
      await page.setViewportSize({width,height:860});
      await page.goto('/');
      await expect(page.locator('.galleryCard')).toHaveCount(2);
      const search = page.getByRole('searchbox', {name:'Search all recordings'});
      await search.fill('lentil pudding');
      await expect(page.locator('.found li')).toHaveCount(1);
      await expect(page.locator('.found mark')).toHaveText('lentil pudding');
      await audit(page,'find-'+width);
      await search.press('Tab');
      await page.keyboard.press('Tab');
      await expect(page.locator('.found a')).toBeFocused();
      await page.keyboard.press('Enter');
      await expect(page).toHaveURL(/#lesson\/line\/1$/);
      await at(page,0);
      await expect(page.locator('blockquote')).toContainText('Maldivian lentil pudding');
      await expect(page.locator('.frameLink, .observation')).toHaveCount(0);
      const inside = page.getByRole('searchbox',{name:'Search this transcript'});
      await inside.fill('.*');
      const list = page.getByRole('list', {name:'Timed transcript'});
      await expect(list.locator('li')).toHaveCount(0);
      await expect(page.locator('.lineCount')).toContainText('No match');
      await page.getByRole('button',{name:'Clear search'}).press('Space');
      await expect(inside).toBeFocused();
      await inside.fill('MUGU IS');
      await expect(list.locator('li')).toHaveCount(1);
      await page.getByRole('checkbox',{name:/Pause after/}).check();
      await list.getByRole('button').press('Enter');
      await expect.poll(()=>page.locator('video').evaluate((v:HTMLVideoElement)=>!v.paused)).toBe(true);
      await at(page,7579);
      await expect(page.locator('blockquote')).toContainText('word for lentils');
      await expect(page.locator('.sr[aria-live]')).toContainText('end of the selected line');
      await audit(page,'one-line-'+width);
      await inside.fill('washed');
      await list.getByRole('button').press('Enter');
      await expect(page.locator('blockquote')).toContainText('washed lentils');
      await expect(page.locator('.frameLink')).toContainText('0:30.750');
      await page.locator('.tick').nth(4).click();
      await at(page,42300);
      await expect(page.locator('.preview')).toContainText('Cue preview');
      await expect(page.locator('.unknown')).toBeVisible();
      const compare = page.getByRole('button',{name:'Compare 3 frames'});
      await compare.press('Enter');
      const dialog = page.getByRole('dialog');
      await dialog.getByRole('button',{name:'Two frames'}).press('Space');
      const lesson = readLesson(await (await page.request.get('/lesson/result.json')).json());
      const candidates = lesson.moments[4].candidates;
      for(const [a,b] of [[0,1],[1,2],[0,2]]) {
        const pair = [candidates[a],candidates[b]];
        await dialog.getByRole('button',{name:pair.map(f=>f.frame_id).join(' and ')}).press('Enter');
        await expect(dialog).toContainText('no selection');
        await expect(dialog.locator('.pair')).not.toContainText('Selected');
        for (const [j,candidate] of pair.entries()) {
          const img = dialog.locator('.pair img').nth(j);
          await expect.poll(()=>img.evaluate((el:HTMLImageElement)=>el.naturalWidth)).toBe(480);
          const digest = await img.evaluate(async(el:HTMLImageElement)=>{
            const bytes=await (await fetch(el.src)).arrayBuffer();
            const data=await crypto.subtle.digest('SHA-256',bytes);
            return Array.from(new Uint8Array(data),x=>x.toString(16).padStart(2,'0')).join('');
          });
          expect(digest).toBe(candidate.sha256);
        }
      }
      await audit(page,'pairs-'+width);
      await dialog.locator('.pair button').last().press('Enter');
      await at(page,candidates[2].at_ms);
      await expect(page.locator('.unknown')).toBeVisible();
      await expect(page.locator('.frameLink')).toHaveCount(0);
      await expect(compare).toBeFocused();
      await audit(page,'unknown-'+width);
    });
  }

  test('archive line links apply the second source offset and reject missing rows', async ({page})=>{
    await page.goto('/');
    await expect(page.locator('.galleryCard')).toHaveCount(2);
    const lesson=readLesson(await (await page.request.get('/held-out/result.json')).json());
    const i=lesson.transcript.utterances.findIndex(l=>l.text.toLowerCase().includes('tomato paste'));
    expect(i).toBeGreaterThan(-1);
    await page.getByRole('searchbox').fill('tomato paste');
    await page.locator('.found a').first().click();
    const line=lesson.transcript.utterances[i];
    await at(page,line.start_ms-lesson.source.start_ms);
    await expect(page.locator('blockquote')).toHaveText('“'+line.text+'”');
    await page.goto('/#lesson/line/200');
    await expect(page.getByRole('alert')).toContainText('unavailable');
    await expect(page.locator('video, blockquote')).toHaveCount(0);
    await page.getByRole('link',{name:'Open the whole recording'}).click();
    await expect(page.locator('.tick')).toHaveCount(7);
    await page.locator('.tick').nth(4).click();
    await at(page,42300);
    await page.locator('video').evaluate((v:HTMLVideoElement)=>{v.currentTime=42.45;});
    await expect(page.locator('blockquote')).toContainText('stir in the sugar');
    await page.locator('video').evaluate((v:HTMLVideoElement)=>{v.currentTime=43;});
    await expect(page.locator('blockquote, .frameLink, .tick[aria-current]')).toHaveCount(0);
  });
}
