// Test-only transcript shapes. No media is supplied or inferred.
import {readFileSync} from 'node:fs';
import {bound,validateCatalog,fingerprint} from '../frontend/src/books/catalog.ts';
import {ask,indexBooks,lookup} from '../frontend/src/books/retrieval.ts';
const groups={};
const failures={actions:[],lookup:[],answers:[],unsupported:[],references:[],draft:[]};
for(const {group,n,chapter,expected} of JSON.parse(readFileSync(0,'utf8'))){
  const shelf={version:'private-books-1',chapters:[chapter]};
  await validateCatalog(shelf);
  const index=indexBooks([chapter]);
  const k=chapter.origin.language;
  const score=groups[k]??={actions:0,match:0,lookup:0,found:0,measures:0,exact:0,unknown:0,refused:0};
  if(group==='actions'){
    const [terms,query]=expected;
    score.actions++;
    if(JSON.stringify(chapter.navigation.items.map(i=>i.event.term))===JSON.stringify(terms)) score.match++;
    else failures.actions.push(n);
    if(query){
      score.lookup++;
      if(lookup(index,query).some(r=>r.book===0&&r.line===0)) score.found++;
      else failures.lookup.push(n);
    }
  }else{
    const [question,expectedMeasure,ingredient]=expected;
    const reply=ask(index,question,0);
    if(expectedMeasure){
      score.measures++;
      if(reply.kind==='stated'&&reply.value.measure.text===expectedMeasure&&reply.value.ingredientRef.text===ingredient&&
        reply.value.context.text===chapter.quotes[0].line.text) score.exact++;
      else failures.answers.push(n);
    }else{
      score.unknown++;
      if(reply.kind==='unknown') score.refused++;
      else failures.unsupported.push(n);
    }
    if(reply.kind==='stated'&&[reply.value.measure,reply.value.ingredientRef,reply.value.context].some(c=>!bound([chapter],c)))
      failures.references.push(n);
    for(const kind of ['DRAFT','NOTES']){
      const origin={...chapter.origin,kind,engine:kind==='DRAFT'?'Test':null};
      const changed={...chapter,origin,speech:await fingerprint(origin,chapter.quotes)};
      await validateCatalog({...shelf,chapters:[changed]});
      if(ask(indexBooks([changed]),question,0).kind!=='unknown') failures.draft.push(n);
    }
  }
}
console.log(JSON.stringify({groups,failures}));
