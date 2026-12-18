import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { browse, host } from './browser.mjs';

const out = 'artifacts/review/archive';
await mkdir(out, { recursive: true });
await browse(async browser => {
  for (const [width,height] of [[1366, 820], [360,800], [1024,768], [1920,1080]]) {
    const page = await browser.newPage({ viewport:{width,height}, reducedMotion:'reduce' });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type()==='error') errors.push(m.text().slice(0,90)); });
    page.setDefaultTimeout(8000);
    async function shot(name, fullPage = true) {
      await page.screenshot({path:out + '/' + name + '-' + width + '.png', fullPage});
      const before= await page.evaluate(()=>document.documentElement.scrollWidth);
      assert.ok(before <= width, name + ' overflow ' + before + ' > ' + width);
    }
    await page.goto(host);
    await page.waitForFunction(()=>document.querySelectorAll('.cover video').length===2 &&
      [...document.querySelectorAll('.cover video')].every(v => v.readyState>=2 && v.currentTime>0 && !v.seeking));
    await shot('gallery');
    await page.locator('.galleryCard').first().click();
    await page.locator('.cueButton').nth(1).click();
    await page.locator('.frameLink').click();
    await page.waitForFunction(()=>!document.querySelector('video').seeking && document.querySelector('video').currentTime===30.75);
    await page.evaluate(()=>scrollTo(0,0));
    await shot('player');
    await page.locator('.compare').click();
    await shot('compare',false);
    await page.getByRole('button',{name:'Earlier and selected'}).click();
    await shot('earlier',false);
    await page.keyboard.press('Escape');
    await page.getByRole('link',{name:'Evidence', exact:true}).click();
    await page.locator('.trial').last().waitFor();
    await shot('evidence');
    await page.getByRole('link',{name:'Open Jollof rice'}).click();
    await page.locator('.cueButton').nth(4).click();
    await page.locator('.frameLink').click();
    await page.waitForFunction(()=>!document.querySelector('video').seeking && document.querySelector('video').currentTime===42);
    await page.evaluate(()=>scrollTo(0,0));
    await shot('field');
    console.log(width, 'px · 6 views captured · page errors',errors);
    assert.deepEqual(errors, []);
    await page.close();
  }
});
