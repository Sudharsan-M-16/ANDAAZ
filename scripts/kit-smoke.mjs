// Exercise the files the recipient actually gets. No personal profile or network.
import assert from 'node:assert/strict';
import { readFile, stat } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { chromium } from '../frontend/node_modules/playwright/index.mjs';
import { browse, host } from './browser.mjs';

const root = resolve(process.argv[2]);
const movie = process.argv.includes('--movie');
const widths = [1366, 360];

async function checkReviewPage() {
  const browser = await chromium.launch(movie && process.platform === 'win32'
    ? { channel: 'msedge', chromiumSandbox: true, headless: true }
    : { headless: true });
  try {
    const cut = JSON.parse(await readFile('scripts/film/edit.json', 'utf8'));
    for (const width of widths) {
      const page = await browser.newPage({ offline: true, viewport: { width, height: 820 } });
      const errors = [];
      page.setDefaultTimeout(12000);
      page.on('pageerror', err => errors.push(err.message));
      page.on('request', req => { if (!req.url().startsWith('file:')) errors.push('network'); });
      await page.goto(pathToFileURL(join(root, 'index.html')).href);
      const files = await page.locator('a').evaluateAll(nodes => nodes.map(a => a.getAttribute('href')));
      for (const path of files) {
        assert.match(path, /^[\w.-]+$/);
        assert((await stat(join(root, path))).isFile());
      }
      const buttons = page.locator('button[data-t]');
      const times = await buttons.evaluateAll(nodes => nodes.map(el => Number(el.dataset.t)));
      assert.equal(times.length, 10);
      assert(times.every((time, i) => (i === 0 || time > times[i - 1]) &&
        cut.shots.some(shot => shot[0] === time)));
      assert.equal(await page.getByText('Watch AWS Strands run').getAttribute('data-t'), '96.48');
      assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
      if (movie) {
        await page.waitForFunction(end => document.querySelector('video').duration === end, cut.end);
        for (const [i, time] of times.entries()) {
          await buttons.nth(i).press('Enter');
          await page.waitForFunction(start => {
            const v = document.querySelector('video');
            return v.videoWidth === 1920 && v.videoHeight === 1080 && !v.seeking && !v.paused &&
              !v.error && v.currentTime > start + .12 && v.currentTime < start + 2;
          }, time);
          await page.waitForFunction(index =>
            document.querySelectorAll('button')[index].getAttribute('aria-current') === 'true', i);
        }
        assert(await page.locator('#error').isHidden());
      }
      assert.deepEqual(errors, []);
      console.log(width, 'px ·', files.length, 'local links ·', times.length,
        movie ? 'chapters played in ' + browser.version() : 'chapter times match the cut');
      await page.close();
    }
  } finally { await browser.close(); }
}

async function checkLessons(browser) {
  for (const width of widths) {
    const errors = [];
    const page = await browser.newPage({ viewport: { width, height: 820 } });
    page.setDefaultTimeout(10000);
    page.on('pageerror', err => errors.push(err.message));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin === host) return route.continue();
      errors.push('non-loopback request');
      return route.abort();
    });
    const pausedAt = ms => page.waitForFunction(target => {
      const v = document.querySelector('video');
      return v && v.paused && !v.seeking && v.readyState >= 2 && Math.abs(v.currentTime*1000-target)<2;
    },ms);
    await page.goto(host);
    await page.getByRole('button',{name:'Open Mugu Bondibai'}).press('Enter');
    await page.locator('.cueButton').nth(1).press('Space');
    await pausedAt(28750);
    await page.locator('.frameLink').click();
    await pausedAt(30750);
    await page.getByRole('button',{name:/Play cue/}).click();
    await page.waitForFunction(() => {
      const v = document.querySelector('video');
      return v && !v.paused && !v.seeking && v.videoWidth>0 && v.currentTime>24.1 &&
        v.currentTime<27 && v.getVideoPlaybackQuality().totalVideoFrames>2;
    });
    await page.locator('.cueButton').filter({hasText:/Stir in the sugar/}).click();
    await pausedAt(40125);
    await page.locator('.frameLink').click();
    await pausedAt(42125);
    assert.equal((await page.locator('.unknown').innerText()).trim(),'Amount unknown');
    await page.getByRole('link',{name:'Evidence',exact:true}).click();
    await page.getByText('Inspect the execution record').click();
    assert.match(await page.locator('.challenge').innerText(),/strands\.models\.ollama\.OllamaModel/);
    const trials=await page.locator('.trial').allInnerTexts();
    assert.match(trials[0],/Selected C · 0:30\.750/);
    assert.match(trials[1],/Selected A · 0:30\.750/);
    assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
    await page.goto(host+'/#held-out/5');
    await pausedAt(40000);
    assert.match(await page.locator('blockquote').innerText(),/tomato paste/i);
    await page.locator('.observation summary').click();
    assert.match(await page.locator('.observation details').innerText(),/mound of grains/i);
    assert.deepEqual(errors,[]);
    await page.close();
    console.log(width,'px · playback, seek, speech gap, two recorded SDK decisions and field-test error passed');
  }
}

await checkReviewPage();
if (!movie) await browse(checkLessons, join(root, 'player'));
