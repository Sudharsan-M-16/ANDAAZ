// Local production assets. The only raw film insert comes from the approved 0–64 s excerpt.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { readFileSync, mkdirSync, createReadStream, existsSync } from 'node:fs';
import assert from 'node:assert/strict';

export const film='artifacts/film';
export const kit='artifacts/submission';
export const art=film+'/art';
export const read=name=>JSON.parse(readFileSync(name,'utf8'));
export const edit=read('scripts/film/edit.json');
export const sha=path=>createHash('sha256').update(readFileSync(path)).digest('hex');
export const ffmpeg=args=>execFileSync('ffmpeg',['-nostdin','-y','-loglevel','error',...args],{stdio:'inherit'});
export const development=read('data/sources/mugu-bondibai.json');
export const raw='data/raw/'+development.sha256+'.webm';
export const fp=s=>Math.round(s*25);
export const duration=edit.end;

export async function checkInputs(){
  execFileSync('.venv/bin/python',['scripts/freeze_candidate.py'],{stdio:'inherit'});
  const checksum=createHash('sha256');
  for await (const chunk of createReadStream(raw)) checksum.update(chunk);
  assert.equal(checksum.digest('hex'),development.sha256);
  const rc=read('docs/release/candidate.json');
  const capture=read(film+'/capture.json');
  if(existsSync('docs/release/film.json')){
    const {recordings}=read('docs/release/film.json');
    for(const [path,hash] of Object.entries(recordings)){
      assert.match(path,/^(?:(?:screen|probe)\/)?[a-z]+\.(json|png|webm|txt)$/);
      assert.equal(sha(film+'/'+path),hash,'Unreviewed production input '+path);
    }
  }
  assert.equal(capture.product,rc.product_commit);
  assert.equal(capture.manifest,rc.manifest_sha256);
  assert.equal(capture.movie_sha256,sha(film+'/interaction.webm'));
  for(const [name,photo] of Object.entries(capture.photos)){
    assert.match(name,/^[a-z]+$/);
    assert.equal(sha(film+'/screen/'+name+'.png'),photo.sha256);
  }
  const proof=read(film+'/probe/timestamps.json');
  assert.equal(sha('docs/release/film-proof.json'),proof.proof_sha256);
  for(const [name,hash] of Object.entries(proof.photos)){
    assert.match(name,/^[a-z]+$/);
    assert.equal(sha(film+'/probe/'+name+'.png'),hash);
  }
  for(const [name,hash] of Object.entries(edit.recordings)){
    assert.ok(['interaction.webm','probe/command.webm','probe/command.txt'].includes(name));
    assert.equal(sha(film+'/'+name),hash,'A new take needs a new edit and sync review');
  }
  for(const sequence of [edit.shots,edit.captions]){
    assert.equal(sequence[0][0],0);
    let previous=-1;
    for(const [at] of sequence) {
      assert.ok(at>previous && at<duration && Math.abs(at*25-fp(at))<1e-4,'Invalid edit time '+at);
      previous=at;
    }
  }
  mkdirSync(kit,{recursive:true});
  mkdirSync(art,{recursive:true});
}
