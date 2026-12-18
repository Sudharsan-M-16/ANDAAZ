import { existsSync } from 'node:fs';
import { AxeBuilder } from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import { clock, readLesson, selectedFrame } from '../src/lesson';

const full = existsSync('public/lesson/result.json') && existsSync('public/held-out/result.json');

async function pausedAt(page: Page, expected: number) {
  await expect.poll(() => page.locator('video').evaluate((v: HTMLVideoElement, ms) =>
    v.paused && !v.seeking && Math.abs(v.currentTime * 1000 - ms) < 2, expected)).toBe(true);
}

async function audit(page: Page, name: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
  for (const v of violations) console.log(name,v.impact,v.id,v.nodes.slice(0,4).map(n=>n.target));
  expect(violations.filter(v=>v.impact === 'serious' || v.impact==='critical').map(v=>v.id)).toEqual([]);
}

if (full) {
  for (const width of [360, 1380]) {
    test('keyboard archive, evidence and candidate navigation at ' + width,async ({page})=>{
      await page.setViewportSize({ width, height: 860 });
      await page.goto('/');
      const card=page.getByRole('button',{name:'Open Mugu Bondibai'});
      await expect(card).toBeVisible();
      await expect(page.locator('.galleryCard')).toHaveCount(2);
      expect(await page.locator('.cover video').first().evaluate((v:HTMLVideoElement)=>v.paused)).toBe(true);
      await audit(page,'cookbook');
      await page.keyboard.press('Tab');
      for (let i=0;i<6 && !await card.evaluate(el=>el===document.activeElement);i++) await page.keyboard.press('Tab');
      await expect(card).toBeFocused();
      await expect(card).toHaveCSS('outline-style','solid');
      await page.keyboard.press('Enter');
      const cue=page.locator('.cueButton').nth(1);
      await expect(cue).toBeVisible();
      await cue.focus();
      await page.keyboard.press('Space');
      await pausedAt(page,28750);
      await expect(page.locator('.cueButton').nth(1)).toHaveAttribute('aria-current','true');
      await audit(page,'player');
      const compare=page.getByRole('button',{name:'Compare 3 frames'});
      await compare.press('Enter');
      const dialog=page.getByRole('dialog');
      await expect(dialog).toBeVisible();
      await expect(dialog.getByRole('button',{name:/Inspect/})).toHaveCount(3);
      await expect(dialog.getByRole('button',{name:/Inspect C/})).toHaveAttribute('aria-pressed','true');
      await dialog.getByRole('button',{name:'Earlier and selected'}).press('Space');
      const pair=dialog.locator('.pair');
      await expect(pair.locator('img')).toHaveCount(2);
      await expect(pair).toContainText('Earlier · 0:29.375');
      await expect(pair).toContainText('Selected · 0:30.750');
      await audit(page,'earlier and selected');
      expect(await dialog.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true);
      await pair.getByRole('button',{name:/Earlier/}).press('Enter');
      await pausedAt(page,29375);
      await compare.press('Enter');
      await dialog.getByRole('button',{name:'Single frame'}).press('Space');
      await dialog.getByRole('button',{name:/Inspect B/}).press('Space');
      await expect(dialog.locator('figure')).toContainText('0:29.375');
      await audit(page,'comparison');
      await dialog.getByRole('button',{name:'Show B in the video'}).press('Enter');
      await pausedAt(page,29375);
      await expect(page.locator('.frameLink')).toContainText('0:30.750');
      await page.getByRole('button',{name:/Unknown amounts/}).press('Enter');
      await expect(page.locator('.cueButton')).toHaveCount(5);
      await page.getByRole('button',{name:/Speech only/}).press('Enter');
      await pausedAt(page,42300);
      await expect(page.locator('.unknown')).not.toContainText(/[0-9]/);
      await expect(page.locator('.measures')).toContainText('a minute');
      await expect(page.locator('.frameLink')).toHaveCount(0);
      await compare.click();
      await expect(dialog).toContainText('no selection');
      await expect(dialog.getByRole('button',{name:'Earlier and selected'})).toHaveCount(0);
      await page.keyboard.press('Escape');
      await expect(compare).toBeFocused();
      await page.getByRole('link',{name:'Evidence',exact:true}).press('Enter');
      await expect(page.locator('.trial')).toHaveCount(2);
      await expect(page.locator('.trial').first()).toContainText('Selected C · 0:30.750');
      await expect(page.locator('.trial').last()).toContainText('Selected A · 0:30.750');
      await expect(page.locator('.benchmark')).toContainText('Provisional AI labels');
      await expect(page.locator('tbody tr').first().locator('td')).toHaveText(['N/A','3/6','2/6']);
      await page.getByText('Inspect the execution record').click();
      await expect(page.locator('.challenge')).toContainText('strands.models.ollama.OllamaModel');
      await expect(page.locator('.responsePair pre').first()).toContainText('"frame_id": "C"');
      await expect(page.locator('.responsePair pre').last()).toContainText('"frame_id": "A"');
      await expect(page.locator('.challenge blockquote')).toContainText('one cup of washed lentils');
      await audit(page,'evidence');
      expect(await page.evaluate(()=>document.body.scrollWidth)).toBeLessThanOrEqual(width);
      await page.getByRole('link',{name:'Replay the water pour'}).click();
      await pausedAt(page,28750);
      await expect(page.locator('.frameLink')).toContainText('0:30.750');
      await page.goto('/#held-out/5');
      await pausedAt(page,40000);
      await expect(page.locator('blockquote')).toContainText('tomato paste');
    });
  }

  test('field test keeps the 119 s source offset out of clip-local controls', async ({page})=>{
    await page.goto('/#held-out');
    const result=readLesson(await (await page.request.get('/held-out/result.json')).json());
    const video=page.locator('video');
    await expect(page.locator('.cueButton')).toHaveCount(result.moments.length);
    await video.evaluate((v:HTMLVideoElement)=>{v.textTracks[0].mode='showing';});
    await expect.poll(()=>video.evaluate((v:HTMLVideoElement)=>v.textTracks[0].cues?.length)).toBe(result.transcript.utterances.length);
    const times = await video.evaluate((v:HTMLVideoElement)=>Array.from(v.textTracks[0].cues??[],c=>Math.round(c.startTime*1000)));
    expect(times).toEqual(result.transcript.utterances.map(l=>l.start_ms-result.source.start_ms));
    for(const [i,m] of result.moments.entries()) {
      const frame=selectedFrame(m);
      if (!frame) throw Error('unexpected snapshot');
      await page.locator('.tick').nth(i).click();
      const at=frame.at_ms-result.source.start_ms;
      await pausedAt(page,Math.max(0,at-2000));
      await expect(page.locator('blockquote')).toContainText(result.transcript.utterances[m.utterance_index].text);
      await expect(page.locator('.observation summary')).toHaveText('Unverified AI description');
      await expect(page.locator('.observation details p')).not.toBeVisible();
      await page.getByRole('button',{name:'Pause on selected frame at '+clock(at,true)}).click();
      await pausedAt(page,at);
    }
    await page.getByRole('button',{name:'Transcript',exact:true}).click();
    const lines=page.getByRole('list',{name:'Timed transcript'}).getByRole('button');
    await lines.last().click();
    await expect.poll(()=>video.evaluate((v:HTMLVideoElement)=>!v.paused && v.currentTime>100 && v.currentTime<104)).toBe(true);
  });

  test('a damaged optional excerpt never renders or takes away the original',async({page})=>{
    await page.route('**/held-out/clip.webm',route=>route.fulfill({body:'invalid'}));
    await page.goto('/');
    await expect(page.getByRole('status')).toContainText('Second recording unavailable');
    await expect(page.locator('.galleryCard')).toHaveCount(1);
    await page.locator('.galleryCard').click();
    await expect(page.locator('.cueButton')).toHaveCount(7);
  });
}
