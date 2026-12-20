// Exercise the local worksheet without collecting labels or looking at images.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {chromium} from '../../frontend/node_modules/playwright/index.mjs';

const browser = await chromium.launch();
try {
  for (const width of [1366,360]) {
    const page = await browser.newPage({ viewport:{width,height:860} });
    const failures = [];
    page.setDefaultTimeout(6000);
    page.on('pageerror',()=>failures.push('script error'));
    page.on('download',()=>failures.push('unexpected download'));
    await page.route(/^https?:/,r=>{ failures.push('network request'); return r.abort(); });
    await page.goto(pathToFileURL('artifacts/rc2/blind/index.html').href);
    await page.waitForFunction(()=>document.querySelector('video').readyState>=1);
    const video = page.locator('video');
    assert.ok(Math.abs(await video.evaluate(v=>v.duration)-90) < 0.05);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.ok(await page.isDisabled('#download'));
    assert.ok(await page.isDisabled('#left'));
    await video.evaluate(v=>{v.currentTime=10});
    await page.waitForFunction(()=>!document.querySelector('video').seeking);
    await page.click('[data-for=start]');
    assert.equal(await page.inputValue('#start'),'10.000');
    await page.selectOption('#visible','clear');
    assert.ok(await page.isEnabled('#left'));
    await page.selectOption('#visible','speech');
    assert.ok(await page.isDisabled('#left'));
    assert.equal(await page.locator('ol li').count(),0);
    assert.deepEqual(failures,[]);
    await page.close();
    console.log(width,'px · 90 s · mark 10.000 · visibility controls · export locked · zero HTTP requests');
  }
} finally { await browser.close(); }
