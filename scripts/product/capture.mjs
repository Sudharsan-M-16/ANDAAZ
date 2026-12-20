// Record the compiled player as shipped. No DOM replacement, network model or fixture.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, existsSync, writeFileSync, readFileSync, renameSync } from 'node:fs';
import { setTimeout as wait } from 'node:timers/promises';
import { host } from '../browser.mjs';
import { build, guard, paused, sha, withPlayer } from './player.mjs';

const base='artifacts/product/director';
const take=process.argv[2] ?? 'take';
assert.match(take,/^take[0-9]*$/);
const out=base+'/'+take;
assert(!existsSync(out),'Keep the prior capture and choose a different take number');
mkdirSync(out,{recursive:true});
const viewport={width:1280,height:900};
const proof={commit:build.product_commit, archive:build.preview_sha256,
  created:new Date().toISOString(), viewport, marks:[], photos:{}, events:[]};
async function still(page,name,selector) {
  await page.evaluate(async()=>{
    await document.fonts.ready;
    await Promise.all([...document.images].map(i=>i.decode()));
  });
  const path=out+'/'+name+'.png';
  const image=selector ? await page.locator(selector).screenshot({path}) : await page.screenshot({path});
  proof.photos[name]={sha256:sha(image),route:page.url().split('#')[1]||'gallery', selector:selector??'viewport'};
}
const covers=page=>page.waitForFunction(()=>document.querySelectorAll('.cover video').length===2 &&
  [...document.querySelectorAll('.cover video')].every(v=>v.readyState>=2 && v.currentTime>0 && !v.seeking));

await withPlayer(async browser=>{
  proof.chromium=browser.version();
  const page=await browser.newPage({viewport,deviceScaleFactor:1, reducedMotion:'reduce',
    recordVideo:{dir:out,size:viewport}});
  guard(page);
  const recording=page.video();
  const ms=()=>Math.round(performance.now());
  const mark=name=>proof.marks.push({name,ms:ms()});
  const seen=async time=>{
    await paused(page,time);
    const data=await page.evaluate(()=>({time:Math.round(document.querySelector('video').currentTime*1000),
      selected:document.querySelector('.frameLink b')?.textContent??null,
      cue:document.querySelector('.tick[aria-current]')?.textContent??null,
      unknown:!!document.querySelector('.unknown')}));
    proof.events.push({ms:ms(),...data});
  };
  const control=name=>page.getByRole('button',{name,exact:true});
  const activate=async(target,t=420)=>{
    await target.focus();
    await wait(t);
    await target.press('Enter');
  };
  await page.goto(host);
  await covers(page);
  await wait(850);
  mark('find');
  await wait(1120);
  const find=page.getByRole('searchbox',{name:'Search all recordings'});
  await page.mouse.wheel(0,410);
  await wait(450);
  await find.click();
  await find.pressSequentially('lentil pudding',{delay:90});
  await page.locator('.found mark').waitFor();
  await wait(1170);
  await find.press('Tab');
  await page.keyboard.press('Tab');
  assert.ok(await page.locator('.found a').evaluate(a=>a===document.activeElement));
  await wait(850);
  mark('line');
  await page.keyboard.press('Enter');
  await seen(0);
  assert.equal(await page.locator('.frameLink').count(),0);
  await wait(1350);
  const inside=page.getByRole('searchbox',{name:'Search this transcript'});
  await inside.click();
  await inside.pressSequentially('mugu is',{delay:113});
  await wait(480);
  await page.getByRole('checkbox',{name:/Pause after/}).check();
  await wait(640);
  const row=page.getByRole('list',{name:'Timed transcript'}).getByRole('button');
  await row.focus();
  await wait(720);
  mark('play');
  await row.press('Enter');
  await page.waitForFunction(()=>!document.querySelector('video').paused);
  await seen(7579);
  await wait(1550);
  mark('moments');
  await activate(page.getByRole('button',{name:/^Moments/}));
  await wait(680);
  await activate(page.locator('.cueButton').nth(1),620);
  await seen(28750);
  await wait(2700);
  mark('inspect');
  await wait(390);
  await activate(page.locator('.frameLink'),820);
  await seen(30750);
  await wait(2080);
  await activate(page.locator('.compare'));
  await page.locator('dialog.inspector').waitFor();
  await wait(1550);
  mark('compare');
  await activate(control('Earlier and selected'),620);
  await page.locator('.pair').waitFor();
  await wait(2230);
  await activate(control('A and C'));
  await wait(1200);
  await activate(control('B and C'));
  await wait(1450);
  mark('return');
  await activate(page.locator('.pair button').last(),780);
  await seen(30750);
  await wait(1390);
  await activate(page.locator('.tick').nth(3));
  await seen(40125);
  await wait(980);
  await activate(page.locator('.frameLink'));
  await seen(42125);
  assert.ok(await page.locator('.unknown').isVisible());
  await wait(1640);
  mark('abstain');
  await activate(page.locator('.tick').nth(4));
  await seen(42300);
  assert.equal(await page.locator('.frameLink').count(),0);
  await wait(1210);
  await activate(page.locator('.compare'));
  await wait(650);
  await activate(control('Two frames'));
  await wait(890);
  await activate(control('A and C'));
  assert.match(await page.locator('dialog.inspector').innerText(),/no selection/);
  await wait(1600);
  mark('end');
  await wait(450);
  const end=ms();
  await page.close();
  const path=await recording.path();
  renameSync(path,out+'/player.webm');
  const length=Math.round(1000*Number(execFileSync('ffprobe',['-v','error','-show_entries',
    'format=duration','-of','csv=p=0',out+'/player.webm'],{encoding:'utf8'})));
  assert.ok(length>25000 && length<100000);
  for(const item of [...proof.marks,...proof.events]) item.ms+=length-end;
  proof.movie={duration_ms:length,sha256:sha(readFileSync(out+'/player.webm'))};
  console.log('Motion timing',JSON.stringify(proof.marks));
  console.log('Observed events',JSON.stringify(proof.events));
  const stills=await browser.newPage({viewport,deviceScaleFactor:1.5,reducedMotion:'reduce'});
  guard(stills);
  await stills.goto(host);
  await covers(stills);
  await still(stills,'archive');
  await stills.locator('.galleryCard').first().click();
  for(const [index,time,name] of [[1,30750,'water'],[3,42125,'sugar'],[5,52000,'thicken']]) {
    await stills.locator('.tick').nth(index).click();
    await stills.locator('.frameLink').click();
    await paused(stills,time);
    await still(stills,name,'.details');
    if(index===1) {
      await stills.locator('.compare').click();
      await stills.getByRole('button',{name:'Earlier and selected'}).click();
      await still(stills,'pair','dialog.inspector');
      await stills.keyboard.press('Escape');
    }
  }
  await stills.locator('.tick').nth(4).click();
  await paused(stills,42300);
  await still(stills,'abstain','.details');
  await stills.locator('.compare').click();
  await stills.getByRole('button',{name:'Two frames'}).click();
  await stills.getByRole('button',{name:'A and C'}).click();
  await still(stills,'manual','dialog.inspector');
  await stills.keyboard.press('Escape');
  await stills.getByRole('link',{name:'Evidence',exact:true}).click();
  await stills.locator('.trial').last().waitFor();
  for(const [name,selector] of [['route','.route'],['ordered','.challenge'],['comparison','.benchmark']]){
    await still(stills,name,selector);
  }
  await stills.locator('.benchmark summary').click();
  await still(stills,'performance','.benchmark details');
  await stills.getByRole('link',{name:'Check the tomato paste cue'}).click();
  await paused(stills,40000);
  await stills.locator('.frameLink').click();
  await paused(stills,42000);
  await stills.locator('.observation summary').click();
  await still(stills,'wrong','.details');
  await stills.close();
  const phone=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:2,
    isMobile:true,hasTouch:true,reducedMotion:'reduce'});
  guard(phone);
  await phone.goto(host);
  await covers(phone);
  await still(phone,'mobile');
  await phone.locator('.galleryCard').first().click();
  await phone.locator('.tick').nth(4).click();
  await paused(phone,42300);
  await phone.locator('.compare').click();
  await phone.getByRole('button',{name:'Two frames'}).click();
  await phone.getByRole('button',{name:'A and C'}).click();
  await still(phone,'choice');
  await phone.close();
});
writeFileSync(out+'/capture.json',JSON.stringify(proof,null,2)+'\n',{flag:'wx'});
console.log(Object.keys(proof.photos).length,'browser captures and',proof.movie.duration_ms,'ms recorded in',out);
