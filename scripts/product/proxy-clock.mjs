// Only a generated fixture in the disposable test workspace. Never launch a real reader here.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';

const file = process.argv[2];
assert.match(file, /^data\/jobs\/books\/library-[a-f0-9]{64}\.html$/);
const browser = await chromium.launch();
try {
  for (const width of [360, 1280]) {
    const page = await browser.newPage({ offline:true, viewport:{width, height:850} });
    const problems = [];
    page.setDefaultTimeout(6000);
    page.on('request', req => {
      if (!/^(file|data|blob):/.test(req.url())) problems.push('unexpected network');
    });
    page.on('pageerror', () => problems.push('page error'));
    await page.goto(pathToFileURL(file).href);
    await page.locator('.cover').click();
    const player = page.locator('.viewer video');
    await page.waitForFunction(() => document.querySelector('.viewer video')?.readyState >= 2);
    const errors = [];
    for (const [selector, target, white] of [
      ['.ownerReplay', 5500, true], ['.sourceQuote .time', 2000, true],
      ['.ownerLead', 3500, false], ['.ownerReplay',5500,true]
    ]) {
      await player.evaluate(video => {
        video.dataset.seen = '';
        video.requestVideoFrameCallback((_, meta) => {
          video.dataset.seen = String(meta.mediaTime*1000);
        });
      });
      await page.locator(selector).press('Enter');
      await page.waitForFunction(ms => {
        const v = document.querySelector('.viewer video');
        return v.paused && !v.seeking && v.dataset.seen && Math.abs(v.currentTime*1000-ms)<2;
      },target);
      const got = await player.evaluate(v => {
        const c=document.createElement('canvas');
        c.width=96; c.height=54;
        const ctx=c.getContext('2d');
        ctx.drawImage(v,0,0,96,54);
        const pixel=y=>[...ctx.getImageData(48,y,1,1).data];
        return {pts:Number(v.dataset.seen),top:pixel(5),middle:pixel(27),bottom:pixel(48)};
      });
      assert.ok(got.top[2]>180 && got.bottom[0]>180);
      assert.ok(white ? got.middle[1]>180 : got.middle[1]<40);
      errors.push(Math.abs(got.pts-target));
    }
    assert.ok(errors.every(e => e<=34));
    assert.deepEqual(problems, []);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth), width);
    console.log('Offline WebM browser width',width,'time errors ms',errors,'orientation and center colors checked');
    await page.close();
  }
} finally {
  await browser.close();
}
