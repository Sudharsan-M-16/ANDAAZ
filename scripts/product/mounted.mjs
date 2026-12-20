// TM17 and TM30. Build only in a disposable directory and bind preview to loopback.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { lstat, mkdir, mkdtemp, readFile, readdir, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import { build, preview } from '../../frontend/node_modules/vite/dist/node/index.js';

const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const prefix = '/family/recipes/';
const frontend = resolve('frontend');
const settings = {root: frontend, envFile:false, publicDir:false, logLevel:'error', appType:'mpa'};

async function development(out) {
  // No recursive copy of public/, no job input, and no evaluation recording.
  const folder = join(frontend,'public','lesson');
  assert.ok((await lstat(folder)).isDirectory());
  const expected = JSON.parse(await readFile('data/playback.json','utf8')).lesson;
  const lesson = join(out,'lesson');
  await mkdir(lesson);
  async function copy(name, digest) {
    const file=join(folder,name);
    const info=await lstat(file);
    assert.ok(info.isFile() && info.size<=40_000_000);
    const bytes=await readFile(file);
    assert.equal(sha(bytes), digest);
    await writeFile(join(lesson,name),bytes,{flag:'wx'});
    return bytes;
  }
  const result = JSON.parse(await copy('result.json',expected['result.json']));
  await copy('captions.vtt',expected['captions.vtt']);
  const clip = await copy('clip.webm',result.video_sha256);
  const frames = new Map();
  for (const moment of result.moments) for(const f of moment.candidates) {
    assert.ok(Number.isSafeInteger(f.at_ms) && f.at_ms>=0);
    const name='frame-'+f.at_ms+'.jpg';
    if (frames.has(name)) assert.equal(frames.get(name),f.sha256);
    frames.set(name,f.sha256);
  }
  for (const [name,digest] of frames) await copy(name,digest);
  return {result,clip};
}

async function assemble(out) {
  await build({...settings,build:{outDir:out,emptyOutDir:false}});
  assert.deepEqual((await readdir(out)).sort(),['assets','index.html']);
  const assets = await readdir(join(out,'assets'));
  const html = await readFile(join(out,'index.html'),'utf8');
  assert.equal(assets.length,2);
  for (const ext of ['js','css']) {
    const name=assets.find(x=>x.endsWith('.'+ext));
    assert.match(name,/^index-[a-zA-Z0-9_-]+\.(css|js)$/);
    assert.ok(html.includes('"./assets/'+name+'"'));
    const content=await readFile(join(out,'assets',name),'utf8');
    assert.doesNotMatch(content,/sourceMappingURL=|\/data\/jobs\/|AWS_SECRET_ACCESS_KEY|X-Amz-Signature|(?:AKIA|ASIA)[A-Z0-9]{16}|\/api\/jobs\b|\/owner\/|file:\/\/\/home\//);
  }
  return development(out);
}

async function checkWidth(page) {
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
}

async function mounted(browser,base,{result,clip},width) {
  const context=await browser.newContext({viewport:{width,height:830},serviceWorkers:'block'});
  try {
    const page=await context.newPage();
    page.setDefaultTimeout(8500);
    const errors=[], escaped=[], requests=[];
    page.on('pageerror',e=>errors.push(e.message));
    let allow;
    const delayed=new Promise(resolve=>{allow=resolve;});
    const link=base+'#lesson/2';
    await page.route('**/*',async route=>{
      const r=route.request();
      if (!r.url().startsWith(base) || /[?&]|\.map$/.test(r.url()) ||
          r.headers().authorization || r.headers().cookie || r.method()!=='GET') {
        escaped.push(new URL(r.url()).pathname);
        return route.abort();
      }
      const path=r.url().slice(base.length);
      requests.push(path);
      if (path==='lesson/result.json') await delayed;
      return route.continue();
    });
    try {
      await page.goto(link,{waitUntil:'domcontentloaded'});
      await page.getByRole('status').waitFor();
      await delay(900);
      assert.deepEqual(escaped,[],'lesson asset escaped the nested site');
      assert.match(await page.getByRole('status').innerText(),/Opening/);
      assert.ok(requests.includes('lesson/result.json'));
      assert.equal(await page.locator('video, .observation, .measures').count(),0);
      await checkWidth(page);
    } finally { allow(); }
    const second=result.moments[1];
    const selected=second.candidates.find(f=>f.frame_id===second.alignment.frame_id);
    const t=(selected?.at_ms??result.transcript.utterances[second.utterance_index].start_ms)-result.source.start_ms;
    for(const reload of [false,true]) {
      if (reload) await page.reload();
      // Deep links seek on loadedmetadata. The first cue can render before then.
      await page.locator('.cues li:nth-child(2) .cueButton[aria-current="true"]').waitFor();
      assert.equal(await page.locator('.cueButton[aria-current="true"]').count(),1);
      await page.waitForFunction(ms=>{
        const video=document.querySelector('video');
        return video?.readyState>=2 && !video.seeking && video.paused && Math.abs(video.currentTime*1000-ms)<10;
      },Math.max(0,t-2000));
      assert.equal(page.url(),link);
      await checkWidth(page);
    }
    await page.getByRole('button',{name:'Source & credits'}).click();
    assert.equal(await page.getByRole('link',{name:'Download evidence JSON'}).evaluate(a=>a.href),base+'lesson/result.json');
    await page.keyboard.press('Escape');
    assert.ok(requests.includes('lesson/captions.vtt') && requests.some(x=>/^lesson\/frame-\d+\.jpg$/.test(x)));
    assert.deepEqual(await context.cookies(),[]);
    assert.deepEqual(await page.evaluate(()=>[localStorage.length,sessionStorage.length]),[0,0]);
    assert.deepEqual(errors,[]);
    assert.deepEqual(escaped,[]);
    assert.ok(requests.every(path=>/^(?:|assets\/index-[\w-]+\.(?:js|css)|lesson\/(?:result\.json|captions\.vtt|clip\.webm|frame-\d+\.jpg)|held-out\/result\.json)$/.test(path)));
    const asset=base+'lesson/clip.webm';
    const range=await page.request.get(asset,{headers:{Range:'bytes=2048-4095'}});
    assert.equal(range.status(),206);
    assert.equal(range.headers()['content-range'],'bytes 2048-4095/'+clip.length);
    assert.deepEqual(await range.body(),clip.subarray(2048,4096));
    // Seek an independent native player over HTTP as well as the verified blob above.
    const target=Math.max(t,5000)/1000;
    await page.evaluate(async ({asset,target})=>{
      const probe=document.createElement('video');
      probe.muted=true;
      const loaded=new Promise((resolve,reject)=>{probe.onloadedmetadata=resolve;probe.onerror=reject;});
      probe.src=asset;
      await loaded;
      const sought=new Promise((resolve,reject)=>{probe.onseeked=resolve;probe.onerror=reject;});
      probe.currentTime=target;
      await sought;
      if (Math.abs(probe.currentTime-target)>0.01) throw Error('native seek missed target');
      probe.removeAttribute('src');
      probe.load();
    },{asset,target});
    for (const path of ['owner/','api/jobs','data/jobs/','private/','assets/unknown.js.map']) {
      const response=await page.request.get(base+path,{maxRedirects:0});
      assert.equal(response.status(),404,path);
    }
    assert.deepEqual(errors,[]);
    assert.deepEqual(escaped,[]);
    console.log('Signed-out nested lesson',width,'px, delayed verification, cue 2 reload, captions, in-folder evidence, native seek, exact 206 bytes, no owner routes or storage');
  } finally { await context.close(); }
}

async function empty(browser,tmp,result) {
  // Build a real private viewer with a synthetic, cue-free file in an isolated working directory.
  const video=execFileSync('ffmpeg',['-nostdin','-v','error','-f','lavfi','-i','color=c=gray:s=320x180:r=4:d=30',
    '-c:v','libvpx-vp9','-threads','1','-f','webm','pipe:1']);
  const id=sha(video);
  const test={
    schema_version:1,video_sha256:id,
    source:{role:'private',description:'Private recording',dish:'Synthetic viewer test',credit:'Generated test pattern',sha256:id,start_ms:0,end_ms:30000},
    transcript:{source_sha256:id,provenance:result.transcript.provenance,
      utterances:[{start_ms:2000,end_ms:5000,text:'Synthetic test line.'}]},
    moments:[],provider:result.provider,
  };
  const base='data/jobs/private/'+id;
  const root=join(tmp,base);
  await mkdir(root,{recursive:true});
  await symlink(frontend,join(tmp,'frontend'),'dir');
  const data={'clip.webm':video,'result.json':JSON.stringify(test),'captions.vtt':'WEBVTT\n\n00:00:02.000 --> 00:00:05.000\nSynthetic test line.\n'};
  const integrity={};
  for(const [name,bytes] of Object.entries(data)) {
    await writeFile(join(root,name),bytes);
    integrity[name]=sha(bytes);
  }
  await writeFile(join(root,'integrity.json'),JSON.stringify(integrity));
  execFileSync(process.execPath,[resolve('scripts/private.mjs'),base],{cwd:tmp,timeout:30000});
  const jobs=join(tmp,'data/jobs');
  const filename=(await readdir(jobs)).find(f=>/^lesson-[a-f0-9]{16}\.html$/.test(f));
  const html=await readFile(join(jobs,filename));
  const page=await browser.newPage({viewport:{width:360,height:830},serviceWorkers:'block'});
  try {
    const url='http://127.0.0.1:4178/fixture/';
    const outside=[];
    await page.route('**/*',async route=>{
      if (route.request().url()!==url) { outside.push(route.request().resourceType()); return route.abort(); }
      await delay(1000);
      await route.fulfill({contentType:'text/html',body:html});
    });
    await page.goto(url);
    await page.getByText('No visual cues found.',{exact:false}).waitFor();
    assert.ok(await page.getByRole('button',{name:/Moments/}).isDisabled());
    assert.equal(await page.getByRole('button',{name:'Transcript',exact:true}).getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('.tick,.measures,.observation,.frameLink').count(),0);
    assert.equal(await page.locator('video').evaluate(v=>v.paused),true);
    await checkWidth(page);
    await page.getByRole('list',{name:'Timed transcript'}).getByRole('button').press('Enter');
    await page.waitForFunction(()=>document.querySelector('video')?.currentTime>=2);
    assert.deepEqual(outside,[]);
    console.log('360 px synthetic zero-cue private viewer, delayed delivery, no autoplay, transcript keyboard seek, no network dependency');
  } finally { await page.close(); }
}

const tmp=await mkdtemp(join(tmpdir(),'andaaz-mounted-'));
try {
  const out=join(tmp,'site');
  const data=await assemble(out);
  const server=await preview({...settings,base:prefix,build:{outDir:out},preview:{host:'127.0.0.1',port:0,strictPort:true,open:false}});
  try {
    const base='http://127.0.0.1:'+server.httpServer.address().port+prefix;
    const browser=await chromium.launch({headless:true});
    try {
      for(const width of [360,1280]) await mounted(browser,base,data,width);
      await empty(browser,tmp,data.result);
    } finally { await browser.close(); }
  } finally { await server.close(); }
} finally { await rm(tmp,{recursive:true,force:true}); }
