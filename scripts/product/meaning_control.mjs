// Compare with the actual private reader. No user query crosses a network.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {validateCatalog} from '../../frontend/src/books/catalog.ts';
import {lookup,indexBooks} from '../../frontend/src/books/retrieval.ts';

const {shelf,tasks}=JSON.parse(readFileSync(0,'utf8'));
const {chapters}=await validateCatalog(shelf);
const index=indexBooks(chapters);
assert.equal(index.rows.length,45);
assert.equal(tasks.length,104);
const results=tasks.map(({book,text})=>{
  const search=scope=>lookup(index,text,scope).slice(0,5).map(r=>index.rows.indexOf(r));
  return [book<0?[]:search(book),search(undefined)];
});
process.stdout.write(JSON.stringify(results));
