// Record real, bounded local Strands turns on the development recording only.
// In replay mode the same images and stdout come from hash-checked receipts.
import { execFileSync, spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { createInterface } from 'node:readline';
import { setTimeout as wait } from 'node:timers/promises';
import assert from 'node:assert/strict';
import { chromium } from '../../frontend/node_modules/playwright/index.mjs';

const args = process.argv.slice(2);
assert.ok(args.length === 1 && ['--fresh','--replay'].includes(args[0]), 'choose --fresh or --replay');
const fresh = args[0] === '--fresh';
const sha = data => createHash('sha256').update(data).digest('hex');
const folder = fresh ? 'artifacts/film/probe' : 'artifacts/review/command-replay';
const save = (name, value) => writeFile(folder + '/' + name, value);
const json = async p => JSON.parse(await readFile(p, 'utf8'));

execFileSync('.venv/bin/python', ['scripts/freeze_candidate.py'], {stdio: 'inherit'});
const result = await json('frontend/dist/lesson/result.json');
const moment = result.moments.find(m => m.cue === 'hydrate');
const quote = result.transcript.utterances[moment.utterance_index].text;
const frames = await Promise.all(moment.candidates.map(async sample => {
  const data = await readFile('frontend/dist/lesson/frame-' + sample.at_ms + '.jpg');
  assert.equal(sha(data), sample.sha256);
  return { at: sample.at_ms, url:'data:image/jpeg;base64,' + data.toString('base64') };
}));
await mkdir('artifacts/film', {recursive:true});
// A fresh attempt may never replace an existing take or trigger on replay.
await mkdir(folder, {recursive:!fresh});
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: {width:1920, height:900},
  ...(fresh ? {recordVideo:{dir: folder, size:{width:1920,height:900}}} : {}),
});
const page = await context.newPage();
await page.route('**/*', route => route.abort());
const recording = page.video();
const timing = [];
const lines = [];
const photos = {};
const start = performance.now();
let exitCode;
try {
  await page.setContent(`<!doctype html><html lang="en"><meta charset="UTF-8">
    <style>
    * { box-sizing:border-box }
    body {margin:0;background:#f9f7f1;color:#20382e;padding:36px 122px;font:30px "Ubuntu Sans", Ubuntu,sans-serif}
    header, .frames, .status {display:flex;align-items:center;justify-content:space-between}
    header {font-weight:550;color:#994024;letter-spacing:3px;font-size:24px}
    h1 {margin:11px 0 14px;font:54px "DejaVu Serif",serif;letter-spacing:-2px}
    .line {font-size:29px;line-height:1.25;margin:0 0 16px}
    figure {margin:0;background:#fffefb;border-radius:12px;overflow:hidden}
    img {display:block;width:540px;height:268px;object-fit:contain;background:#172e24}
    figcaption {padding:9px 20px;text-align:center;font-size:26px;font-weight:550}
    .terminal {background:#162c24;color:#fefcf6;border-radius:14px;margin:19px 0 0;padding:20px 36px}
    .status {color:#f4bd8f;margin:0 0 9px;font-size:24px}
    pre {font:29px/1.32 'DejaVu Sans Mono',monospace;margin:0}
    .call {color:#bfe4cf} .selected {color:#ffd2a4}
    </style>
    <header>AWS OPEN SOURCE <span id="label"></span></header>
    <h1 id="route"></h1>
    <div class="line"></div><div class="frames"></div>
    <div class="terminal"><div class="status"><b>$ make vision-check</b><span id="status">stdout excerpt</span></div><section></section></div>
    </html>`);
  await page.evaluate(({quote, fresh}) => {
    document.querySelector('.line').textContent = '“' + quote + '”';
    document.querySelector('#label').textContent = fresh ? 'LOCAL COMMAND CAPTURE' : 'REPLAY OF COMMAND OUTPUT';
  }, {quote,fresh});

  async function show(line) {
    timing.push(Math.round(performance.now() - start));
    lines.push(line);
    const n=lines.length;
    if(n === 2) {
      const provider=JSON.parse(line);
      assert.deepEqual(provider,result.provider);
      await page.locator('#route').evaluate((node,s)=>{node.textContent=s;},
        provider.route.replace('strands-agents','Strands Agents') + '  /  ' + provider.model);
    } else if(n >= 3 && n <= 8) {
      const order = n===3 || n===6;
      const turn = n<6 ? frames : [...frames].reverse();
      if (order) {
        assert.ok(line.startsWith('FRESH · Strands Agent.invoke_async'));
        assert.ok(line.endsWith('['+turn.map(s=>s.at).join(', ')+'] ms'));
      }
      await page.evaluate(async ({line,order,turn,n})=>{
        if (order) {
          const strip=document.querySelector('.frames');
          const items=await Promise.all(turn.map(async (sample,i)=>{
            const fig=document.createElement('figure'),pic=new Image(),cap=document.createElement('figcaption');
            pic.src=sample.url;
            await pic.decode();
            cap.textContent='ABC'[i]+'    /    '+(sample.at/1000).toFixed(3)+' s';
            fig.append(pic,cap);
            return fig;
          }));
          strip.replaceChildren(...items);
        }
        const out=document.createElement('pre');
        out.textContent=line;
        out.className=order?'call':(n===5||n===8?'selected':'');
        document.querySelector('section').append(out);
      }, {line,order,turn,n});
    }
    if ([3,5,6,8].includes(n)) {
      const name={3:'start',5:'first',6:'reverse',8:'both'}[n];
      const path=folder+'/'+name+'.png';
      photos[name]=sha(await page.screenshot({path}));
    }
  }

  if(fresh) {
    const worker=spawn('make',['--no-print-directory','vision-check'],{
      env:{...process.env,NO_PROXY:'localhost,127.0.0.1'},
      stdio:['ignore','pipe','inherit']
    });
    const closed=once(worker,'close');
    try {
      for await (const line of createInterface({input:worker.stdout, crlfDelay:Infinity})) {
        process.stdout.write(line+'\n');
        await show(line);
      }
    } finally {
      [exitCode]=await closed;
      await save('command.txt', lines.join('\n')+'\n');
    }
    assert.equal(exitCode,0,'vision-check failed');
  } else {
    const film=await json('docs/release/film.json');
    assert.match(film.command_sha256,/^[a-f0-9]{64}$/);
    const log=await readFile('evidence/'+film.command_sha256+'.txt','utf8');
    assert.equal(sha(log),film.command_sha256);
    for (const line of log.trimEnd().split('\n')) await show(line);
  }
  assert.equal(lines.length,9);
  const trace=/^Trace (artifacts\/probes\/[0-9a-f]{32}\/strands-proof\.json) sha256=([a-f0-9]{64})$/.exec(lines.at(-1));
  assert.ok(trace);
  const source=fresh?trace[1]:'docs/release/film-proof.json';
  assert.equal(sha(await readFile(source)),trace[2]);
  const valid=await page.evaluate(()=>[document.documentElement.scrollHeight,document.documentElement.scrollWidth]);
  assert.deepEqual(valid,[900,1920],'command output outside film');
  await page.locator('#status').evaluate((node,d)=>{node.textContent='stdout excerpt    /    exit 0    /    trace SHA-256  '+d;},trace[2].slice(0,16));
  photos.exit=sha(await page.screenshot({path:folder+'/exit.png'}));
  if(fresh) {
    await copyFile(source,folder+'/proof.json');
    await save('timestamps.json', JSON.stringify({line_ms:timing,photos,proof_sha256:trace[2]},null,2)+'\n');
    await wait(1800);
  }
} finally {
  await context.close();
  await browser.close();
}
if(fresh) await copyFile(await recording.path(),folder+'/command.webm');
