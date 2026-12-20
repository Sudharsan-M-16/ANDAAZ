// Exercise the extracted product ZIP without using the working tree as the site.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { browse, host } from '../browser.mjs';
import assert from 'node:assert/strict';

export const build = JSON.parse(readFileSync('docs/evaluation/product/build.json'));
export const sha = bytes => createHash('sha256').update(bytes).digest('hex');
export function guard(page) {
  page.setDefaultTimeout(9000);
  page.on('pageerror', error => { throw error; });
  page.on('request', req => {
    assert.ok([host+'/', 'blob:'+host+'/'].some(s => req.url().startsWith(s)), 'Unexpected network access');
  });
}

export async function withPlayer(work) {
  const archive = 'artifacts/product/ANDAAZ-private-preview.zip';
  const temp = mkdtempSync(join(tmpdir(),'andaaz-preview-'));
  try {
    // Validate and extract the same bytes, including the loopback server.
    const buf = readFileSync(archive);
    assert.equal(sha(buf), build.preview_sha256);
    execFileSync('.venv/bin/python',['-c',
      'import io,sys,zipfile; zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())).extractall(sys.argv[1])',
      temp],{input:buf});
    await browse(work, temp);
  } finally { rmSync(temp, {recursive:true,force:true}); }
}

export async function paused(page, ms) {
  await page.waitForFunction(target => {
    const v=document.querySelector('video');
    return v && v.paused && !v.seeking && v.readyState >= 2 && Math.abs(v.currentTime*1000-target)<2;
  },ms);
}

if (process.argv.includes('--check-player')) {
  await withPlayer(async browser => {
    for (const width of [360,1280]) {
      const page=await browser.newPage({viewport:{width,height:900},reducedMotion:'reduce'});
      guard(page);
      await page.goto(host);
      const search=page.getByRole('searchbox',{name:'Search all recordings'});
      await search.fill('lentil pudding');
      await page.locator('.found a').press('Enter');
      await paused(page,0);
      assert.equal(await page.locator('.frameLink').count(),0);
      await page.getByRole('searchbox',{name:'Search this transcript'}).fill('mugu is');
      await page.getByRole('checkbox',{name:/Pause after/}).check();
      await page.getByRole('list',{name:'Timed transcript'}).getByRole('button').press('Enter');
      await page.waitForFunction(()=>!document.querySelector('video').paused);
      await paused(page,7579);
      await page.locator('.tick').nth(1).press('Enter');
      await paused(page,28750);
      await page.locator('.frameLink').press('Enter');
      await paused(page,30750);
      await page.locator('.tick').nth(4).press('Enter');
      await paused(page,42300);
      await page.locator('.compare').press('Enter');
      await page.getByRole('button',{name:'Two frames'}).press('Space');
      await page.getByRole('button',{name:'A and C'}).press('Enter');
      assert.match(await page.getByRole('dialog',{name:'Compare frames'}).innerText(), /no selection/);
      await page.locator('.pair button').last().press('Enter');
      await paused(page,47750);
      assert.equal(await page.locator('.frameLink').count(),0);
      assert.ok(await page.locator('.unknown').isVisible());
      await page.getByRole('link',{name:'Evidence',exact:true}).click();
      await page.locator('.trial').last().waitFor();
      assert.equal(await page.locator('.trial').count(),2);
      await page.getByRole('link',{name:'Check the tomato paste cue'}).click();
      await paused(page,40000);
      await page.locator('.frameLink').press('Enter');
      await paused(page,42000);
      assert.equal(await page.evaluate(()=>document.body.scrollWidth<=innerWidth),true);
      assert.equal((await page.request.get(host+'/owner')).status(),404);
      assert.equal((await page.request.post(host+'/lesson/result.json')).status(),405);
      await page.close();
      console.log(width,'px · search, line stop, water, abstention A+C, archived SDK turns, Jollof and read-only checks passed');
    }
    console.log('Chromium',browser.version(),'· unpacked private viewer',build.preview_sha256);
  });
}
