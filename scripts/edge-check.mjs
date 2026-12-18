// Opt-in. Run with Windows node.exe from WSL against the real local build.
import { spawn } from 'node:child_process';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { chromium } from '../frontend/node_modules/playwright/index.mjs';

const host = 'http://127.0.0.1:5174';
const child = spawn(process.execPath, ['play.mjs', '--probe'], { stdio: ['ignore', 'pipe', 'inherit'] });
try {
  const [data] = await Promise.race([
    once(child.stdout, 'data'),
    once(child, 'exit').then(() => { throw new Error('Local server did not start'); }),
  ]);
  assert.ok(String(data).includes(host));
  const browser = await chromium.launch({ channel: 'msedge', chromiumSandbox: true, headless: true, timeout: 15000 });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
    const errors = [];
    page.setDefaultTimeout(10000);
    page.on('pageerror', error => errors.push(error.message));
    page.on('requestfailed', req => {
      console.log('Network event', req.resourceType(), new URL(req.url()).protocol, req.failure()?.errorText);
    });
    for (const path of ['/lesson/secret.json', '/.git/config', '/%2e%2e/README.md']) {
      assert.equal((await page.request.get(host + path)).status(), 404);
    }
    assert.equal((await page.request.post(host)).status(), 405);
    assert.equal((await page.request.get(host, { headers: { Host: 'example.org' } })).status(), 403);
    const range = await page.request.get(host + '/lesson/clip.webm', { headers: { Range: 'bytes=0-99' } });
    assert.equal(range.status(), 206);
    assert.equal((await range.body()).length, 100);
    console.log('Host, path, read-only and byte-range checks passed.');
    await page.goto(host);
    const gallery = page.getByRole('button', { name: /Open Mugu Bondibai/i });
    await page.locator('video, .galleryCard').first().waitFor();
    if (await gallery.isVisible()) await gallery.click();
    await page.locator('video').waitFor();
    await page.waitForFunction(() => document.querySelector('video')?.readyState >= 2);
    await page.locator('.cueButton').nth(1).click();
    await page.locator('.frameLink').click();
    await page.waitForFunction(() => {
      const v = document.querySelector('video');
      return v.paused && !v.seeking && Math.abs(v.currentTime - 30.750) < 0.002;
    });
    await page.screenshot({ path: 'artifacts/review/windows-edge.png', fullPage: true });
    console.log('Windows Edge', browser.version(), 'decoded the recording and paused at 30.750 s.');
    await page.locator('video').evaluate(v => v.play());
    await page.waitForFunction(() => document.querySelector('video').currentTime > 31);
    assert.deepEqual(errors, []);
    console.log('Playback advanced. No page errors.');
  } finally { await browser.close(); }
} finally { child.kill(); }
