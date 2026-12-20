/** A relation records which words share a short piece of speech. No inferred use. */
import {bound,cite,insist,leadIn,points,type Citation} from './catalog.ts';
import {named,norm,tags,type Role} from './topics.ts';
import type {Lookup} from './retrieval.ts';

export type Term = {id:string; role:Role; key:string};
export type Mention = {node:string; span:Citation; phrase:number; at_ms:number; clock:'word'|'line'};
export type Passage = {quote:Citation; prior?:Citation; mentions:Mention[]};
export type Network = {terms:Term[]; lines:Passage[]};
const boundary=/[,;:.!?।॥\n]|(?:^|\s)(?:and|but|then|or|instead|except|without|और|या|फिर|लेकिन|மற்றும்|பிறகு|ஆனால்)(?=\s|$)/iu;

export function network(index:Lookup):Network{
  const terms=new Map<string,Term>();
  const lines:Passage[]=[];
  let n=0;
  for(const [book,ch] of index.books.entries()){
    for(const [line,q] of ch.quotes.entries()){
      const row=index.rows[n++];
      insist(row?.book===book&&row.line===line&&q.line.text===row.text);
      const labels=tags(row.text);
      insist(labels.length===row.terms.length);
      const quote=cite(index.books,row);
      const prior=leadIn(ch,line)?cite(index.books,{book,line:line-1}):undefined;
      insist(bound(index.books,quote)&&(!prior||bound(index.books,prior)));
      let previous=0,phrase=0;
      const mentions=labels.map(({role,key,from,to},pos):Mention=>{
        const check=row.terms[pos];
        insist(check.key===key&&check.role===role&&check.from===from&&check.to===to);
        const span=cite(index.books,row,from,to), id=role+':'+key;
        insist(bound(index.books,span)&&named(span.text)?.key===key);
        if(boundary.test(points(row.text,previous,from)))phrase++;
        previous=to;
        terms.set(id,{id,role,key});
        const word=q.words.find(w=>w.begin===from&&w.finish<=to);
        return {node:id,span,phrase,at_ms:word?.at_ms??quote.start_ms,clock:word?'word':'line'};
      });
      lines.push({quote,prior,mentions});
    }
  }
  insist(n===index.rows.length);
  return {terms:Array.from(terms.values()).sort((a,b)=>a.key<b.key?-1:a.key===b.key?0:1),lines};
}

export function topicsFor(graph:Network,role:Role,input:string,book?:number){
  const alias=named(input), query=norm(input);
  const inScope=new Set(graph.lines.filter(p=>book===undefined||p.quote.book===book)
    .flatMap(p=>p.mentions.map(m=>m.node)));
  return graph.terms.filter(t=>t.role===role&&inScope.has(t.id)&&
    (!query||t.key.includes(query)||alias?.key===t.key));
}

// The two terms share a local phrase in the very same utterance. A single line
// can contain unrelated alternatives, so do not join a whole line by default.
export function connections(graph:Network,primary:string,book?:number){
  const others=new Map<string,Passage[]>(),lines:Passage[]=[];
  for(const p of graph.lines){
    if(book!==undefined&&book!==p.quote.book)continue;
    const phrases=new Set(p.mentions.filter(m=>m.node===primary).map(m=>m.phrase));
    if(!phrases.size)continue;
    lines.push(p);
    const nearby=new Set(p.mentions.filter(m=>m.node!==primary&&phrases.has(m.phrase)).map(m=>m.node));
    for(const term of nearby){
      if(!others.has(term))others.set(term,[]);
      others.get(term)?.push(p);
    }
  }
  return {lines,others};
}

export function sharedPhrases(graph:Network){
  const edges=new Map<string,{ingredient:string;technique:string;witnesses:Citation[]}>();
  for(const line of graph.lines){
    const phrases=new Map<number,Set<string>>();
    for(const m of line.mentions){
      if(!phrases.has(m.phrase))phrases.set(m.phrase,new Set());
      phrases.get(m.phrase)?.add(m.node);
    }
    for(const group of phrases.values()){
      const words=[...group];
      for(const a of words.filter(t=>t.startsWith('ingredient:'))){
        for(const b of words.filter(t=>t.startsWith('technique:'))){
          const key=a+'|'+b;
          const edge=edges.get(key)??{ingredient:a.slice(11),technique:b.slice(10),witnesses:[]};
          if(edge.witnesses.at(-1)!==line.quote)edge.witnesses.push(line.quote);
          edges.set(key,edge);
        }
      }
    }
  }
  return [...edges.values()];
}

export function exportNetwork(index:Lookup){
  const graph=network(index);
  return {
    version:'culinary-mentions-1',private:true,
    scope:'Excerpt mentions only. Each contains edge links a source to an exact line. A mentions edge links its Unicode span to a search term. Equal phrase numbers within a line mean proximity only. No ingredient use or quantity is inferred.',
    recordings:index.books.map(({origin,speech},book)=>({book,origin,speech})),
    terms:graph.terms,
    contains:graph.lines.map(({quote,prior})=>({quote,prior})),
    mentions:graph.lines.flatMap(p=>p.mentions)
  };
}
