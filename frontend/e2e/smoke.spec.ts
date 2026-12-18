import { existsSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { clock, readLesson, selectedFrame } from '../src/lesson';
import type { Page } from '@playwright/test';

async function open(page: Page) {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'ANDAAZ' })).toBeVisible();
  return errors;
}

test('a checkout without a local lesson exposes honest readiness and no media controls', async ({ page }) => {
  await page.route('**/lesson/result.json', route => route.fulfill({ status: 404 }));
  const errors = await open(page);
  await expect(page.getByText(/not configured/)).toBeVisible();
  await expect(page.locator('button,video')).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('malformed data cannot render an unverified lesson', async ({ page }) => {
  await page.route('**/lesson/result.json', route => route.fulfill({ json: { schema_version: 1 } }));
  const errors = await open(page);
  await expect(page.getByRole('status')).toContainText('could not be verified');
  await expect(page.locator('button,video')).toHaveCount(0);
  expect(errors).toEqual([]);
});

if (existsSync('public/lesson/result.json')) {
  for (const asset of ['clip.webm', 'frame-*.jpg', 'captions.vtt', 'frame-17750.jpg']) {
    test('withholds the lesson on a checksum mismatch in ' + asset, async ({ page }) => {
      await page.route('**/lesson/' + asset, route => route.fulfill({ body: 'incorrect bytes' }));
      const errors = await open(page);
      await expect(page.getByRole('status')).toContainText('could not be verified');
      await expect(page.locator('video, .observation')).toHaveCount(0);
      expect(errors).toEqual([]);
    });
  }

  test('plays the real clip and seeks every cue and selected frame', async ({ page }) => {
    const errors = await open(page);
    await page.getByRole('button', { name: 'Open Mugu Bondibai' }).click();
    const lesson = readLesson(await (await page.request.get('/lesson/result.json')).json());
    const video = page.locator('video');
    await expect(video).toBeVisible();
    await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.readyState)).toBeGreaterThanOrEqual(2);
    // A requested playback position can differ from the frame sent to the compositor.
    await video.evaluate((v: HTMLVideoElement) => {
      const report: VideoFrameRequestCallback = (_, metadata) => {
        v.dataset.presentedMs = String(Math.round(metadata.mediaTime * 1000));
        v.requestVideoFrameCallback(report);
      };
      v.requestVideoFrameCallback(report);
    });
    const duration = await video.evaluate((v: HTMLVideoElement) => v.duration);
    expect(Math.abs(duration * 1000 - lesson.source.end_ms + lesson.source.start_ms)).toBeLessThan(50);
    await page.getByRole('button', { name: 'Play recording' }).click();
    await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.currentTime)).toBeGreaterThan(0);
    await video.evaluate((v: HTMLVideoElement) => { v.textTracks[0].mode = 'showing'; });
    await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.textTracks[0].cues?.length)).toBe(lesson.transcript.utterances.length);
    const captions = await video.evaluate((v: HTMLVideoElement) =>
      Array.from(v.textTracks[0].cues ?? [], cue => [
        Math.round(cue.startTime * 1000), Math.round(cue.endTime * 1000), (cue as VTTCue).getCueAsHTML().textContent,
      ]));
    expect(captions).toEqual(lesson.transcript.utterances.map(line => [
      line.start_ms - lesson.source.start_ms, line.end_ms - lesson.source.start_ms, line.text,
    ]));
    const buttons = page.getByRole('list', { name: 'Cooking moments' }).getByRole('button');
    await expect(buttons).toHaveCount(lesson.moments.length);
    for (const [i, moment] of lesson.moments.entries()) {
      const line = lesson.transcript.utterances[moment.utterance_index];
      await buttons.nth(i).click();
      await expect(page.locator('blockquote')).toHaveText('“' + line.text + '”');
      await expect(buttons.nth(i)).toHaveAttribute('aria-current', 'true');
      const first = Math.max(0, (selectedFrame(moment)?.at_ms ?? line.start_ms) - lesson.source.start_ms - 2000);
      await expect.poll(() => video.evaluate((v: HTMLVideoElement, ms) =>
        v.paused && !v.seeking && Math.abs(v.currentTime * 1000 - ms) < 2, first)).toBe(true);
      await page.getByRole('button', { name: 'Play utterance at ' + clock(line.start_ms, true) }).click();
      await expect.poll(() => video.evaluate((v: HTMLVideoElement, ms) =>
        !v.paused && !v.seeking && v.currentTime * 1000 >= ms - 5 && v.currentTime * 1000 < ms + 1600,
        line.start_ms - lesson.source.start_ms)).toBe(true);
      for (const amount of moment.amounts) {
        await expect(page.locator('.measures')).toContainText(amount.kind === 'stated' ? amount.quote : 'Amount unknown');
      }
      const frame = selectedFrame(moment);
      if (frame && moment.alignment.kind === 'visual') {
        await expect(page.locator('.observation')).toContainText(moment.alignment.observation);
        await expect.poll(() => buttons.nth(i).locator('img').evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(480);
        await page.getByRole('button', { name: 'Pause on selected frame at ' + clock(frame.at_ms, true) }).click();
        await expect.poll(() => video.evaluate((v: HTMLVideoElement, ms) =>
          v.paused && !v.seeking && Math.abs(v.currentTime * 1000 - ms) < 2,
          frame.at_ms - lesson.source.start_ms)).toBe(true);
        await expect(video).toHaveAttribute('data-presented-ms', String(frame.at_ms - lesson.source.start_ms));
      } else {
        await expect(page.locator('.frameLink')).toHaveCount(0);
        await expect(buttons.nth(i)).toContainText('Speech only');
      }
    }
    await page.getByRole('button', { name: 'Transcript', exact: true }).click();
    const lines = page.getByRole('list', { name: 'Timed transcript' }).getByRole('button');
    await expect(lines).toHaveCount(lesson.transcript.utterances.length);
    await expect(lines.last()).toBeInViewport();
    await lines.first().click();
    await expect.poll(() => video.evaluate((v: HTMLVideoElement) => !v.paused && v.currentTime < 2)).toBe(true);
    await page.getByRole('button', { name: 'Source & credits' }).click();
    const credits = page.getByRole('dialog');
    await expect(credits).toContainText(lesson.source.creator);
    await expect(credits).toContainText(lesson.provider.model);
    await expect(credits.getByText('License review')).toHaveAttribute('href', lesson.source.license.evidence_url);
    await page.keyboard.press('Escape');
    await expect(credits).not.toBeVisible();
    expect(errors).toEqual([]);
  });

  test('phone navigation returns to the video without horizontal overflow', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const errors = await open(page);
    await page.getByRole('button', { name: 'Open Mugu Bondibai' }).click();
    await page.getByRole('list', { name: 'Cooking moments' }).getByRole('button').last().click();
    await expect(page.locator('video')).toBeInViewport({ ratio: 0.99 });
    await expect(page.locator('.measures')).toContainText('Amount unknown');
    expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(390);
    await page.getByRole('button', { name: 'Source & credits' }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog.getByText('License review')).toBeVisible();
    await expect(dialog.getByText(/transcribed the English audio/)).toBeVisible();
    await expect(dialog.getByText(/selected stills/)).toBeVisible();
    await expect(dialog.getByRole('link', { name: 'CC BY 3.0' })).toBeVisible();
    await dialog.getByRole('button', { name: 'Close credits' }).click();
    await page.setViewportSize({ width: 320, height: 640 });
    await expect(page.getByText('Auto-transcribed', { exact: true })).toBeVisible();
    await expect(page.locator('.frameLink b')).toBeVisible();
    expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(320);
    expect(errors).toEqual([]);
  });
} else {
  test('fresh checkout loads without requiring inference', async ({ page }) => {
    const errors = await open(page);
    await expect(page.getByText(/not configured/)).toBeVisible();
    expect(errors).toEqual([]);
  });
}
