// Exercise only development shelves produced by scripts.library in this workspace.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {chromium} from '../../frontend/node_modules/playwright/index.mjs';
import {validateCatalog} from '../../frontend/src/books/catalog.ts';

const transcript=[
  '3d7490aa590014e08420a60dc8d87b854f28ab2f5931156a4c19cb6811ed743f',
  '6170aee6e7e98dd129010f140640db039389805e3546c90240b638026bd6ffae',
  'aa75bc2d680f73db8a65df1fae7d089adc3b3efd68d5a14c821da8fd6441a4a8',
];
export const sha=value=>createHash('sha256').update(value).digest('hex');

export async function shelf(file){
  assert.match(file,/^artifacts\/ultimate\/books\/library-[a-f0-9]{64}\.html$/u);
  const raw=readFileSync(file);
  assert.equal(file,'artifacts/ultimate/books/library-'+sha(raw)+'.html');
  const data=JSON.parse(Buffer.from(raw.toString().split('id="books">')[1].split('</script>')[0],'base64'));
  const {chapters}=await validateCatalog(data);
  assert.deepEqual(chapters.map(ch=>ch.speech),transcript);
  return chapters;
}

export async function check(p){
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  const errors=await p.evaluate(async()=>{
    const report=await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}});
    return report.violations.map(v=>[v.id,v.nodes[0].target]);
  });
  assert.deepEqual(errors,[]);
}
export function landed(p,ms){
  return p.waitForFunction(t=>{
    const v=document.querySelector('.viewer video');
    return v&&v.readyState>=2&&!v.seeking&&Math.abs(v.currentTime*1000-t)<2;
  },ms);
}
export async function saveJson(p,button,name){
  const event=p.waitForEvent('download');
  await button.press('Enter');
  const item=await event;
  assert.equal(item.suggestedFilename(),name);
  const data=JSON.parse(readFileSync(await item.path()));
  await item.delete();
  return data;
}
export async function offline(file,test){
  const chapters=await shelf(file);
  const browser=await chromium.launch();
  try{
    for(const width of [360,1280]){
      const p=await browser.newPage({offline:true,reducedMotion:'reduce',viewport:{width,height:900}});
      const errors=[];
      p.setDefaultTimeout(12000);
      p.on('pageerror',e=>errors.push(e.name));
      p.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push('http')});
      await p.addInitScript({path:'frontend/node_modules/axe-core/axe.min.js'});
      await p.goto(pathToFileURL(file).href);
      await p.locator('.cover').first().waitFor();
      await test(p,width,chapters);
      assert.deepEqual(errors,[]);
      await p.close();
    }
  }finally{await browser.close()}
}
