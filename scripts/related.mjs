// Only row offsets leave this process. Never persist a private query.
import {readFileSync} from 'node:fs';
import {validateCatalog} from '../frontend/src/books/catalog.ts';
import {indexBooks,lookup} from '../frontend/src/books/retrieval.ts';
const {shelf,text,book}=JSON.parse(readFileSync(0,'utf8'));
const {chapters}=await validateCatalog(shelf);
const ix=indexBooks(chapters);
const ids=lookup(ix,text,book??undefined).slice(0,5).map(row=>ix.rows.indexOf(row));
process.stdout.write(JSON.stringify(ids));
