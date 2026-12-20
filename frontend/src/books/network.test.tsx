import {describe,it,expect} from 'vitest';
import {bound,type Chapter} from './catalog';
import {indexBooks} from './retrieval';
import {network,connections,sharedPhrases,exportNetwork,topicsFor} from './network';

function sample(lines:string[],key='a'):Chapter{
  return {
    origin:{title:'Test',credit:'Test only',source:key.repeat(64),proxy:'2'.repeat(64),length_ms:30000,offset_ms:0,
      language:'en',kind:'HUMAN',engine:null,revision:'b'.repeat(64)},
    navigation:{version:'operations-1',proxy_sha256:'2'.repeat(64),binding:'c'.repeat(64),items:[],unindexed:[]},
    speech:key.repeat(64),decisions:[],replays:[],quotes:lines.map((text,i)=>({
      line:{start_ms:i*1000,end_ms:i*1000+800,text},words:[]
    })),
  };
}
describe('Culinary mentions',()=>{
  it('keeps every occurrence and binds exact Unicode references without inventing pairings',()=>{
    const a=sample(['🍲 Add sliced onions, chopped garlic and grated ginger.','Garlic or garlic?','Do not','add oil.']);
    const b=sample(['பூண்டு','लहसुन','Cook until tender.'],'d');
    a.quotes[0].words=[{begin:2,finish:5,at_ms:120,end_ms:310}];
    const ix=indexBooks([a,b]);
    const graph=network(ix);
    const garlic=connections(graph,'ingredient:garlic');
    expect(garlic.lines).toHaveLength(4);
    const pairs=sharedPhrases(graph).filter(e=>e.ingredient==='garlic');
    expect(pairs.map(p=>p.technique)).toEqual(['chop']);
    expect(pairs[0].witnesses[0].line).toEqual(0);
    expect(garlic.others.has('technique:grate')).toBe(false);
    expect(garlic.others.has('technique:slice')).toBe(false);
    expect(garlic.others.get('technique:chop')?.[0].quote.text).toContain('chopped garlic');
    expect(connections(graph,'ingredient:garlic',0).lines).toHaveLength(2);
    expect(connections(graph,'ingredient:oil').lines[0].prior?.text).toBe('Do not');
    expect(topicsFor(graph,'ingredient','பூண்டு').map(n=>n.key)).toEqual(['garlic']);
    expect(topicsFor(graph,'sense','',1).map(n=>n.key)).toEqual(['tender']);
    const exported=exportNetwork(ix);
    expect(exported.contains).toHaveLength(7);
    expect(exported.mentions.filter(m=>m.node==='ingredient:garlic')).toHaveLength(5);
    expect(exported.mentions.every(m=>bound(ix.books,m.span))).toBe(true);
    expect(exported.mentions[0]).toMatchObject({at_ms:120,clock:'word',span:{from:2,to:5,text:'Add'}});
    expect(exported.mentions[1]).toMatchObject({at_ms:0,clock:'line'});
  });
  it('prevents crossover on alternative, warning and sentence boundaries',()=>{
    const ch=sample(['Add oil. Stir water','Add water but never fry oil','Stir milk; heat butter','Water or sugar','Salt then pepper']);
    const links=connections(network(indexBooks([ch])),'ingredient:oil').others;
    expect(links.has('ingredient:water')).toBe(false);
    expect(links.has('technique:stir')).toBe(false);
    const graph=network(indexBooks([ch]));
    expect(connections(graph,'ingredient:milk').others.has('technique:heat')).toBe(false);
    expect(connections(graph,'ingredient:water').others.has('ingredient:sugar')).toBe(false);
    expect(connections(graph,'ingredient:salt').others.has('ingredient:pepper')).toBe(false);
  });
  it('rejects missing, extra or mutated rows and stale tag offsets',()=>{
    for(const fault of ['missing','extra','tag','quote','role']){
      const ix=indexBooks([sample(['boil water.'])]);
      if(fault==='missing')ix.rows=[];
      if(fault==='extra')ix.rows.push(ix.rows[0]);
      if(fault==='tag')ix.rows[0].terms[0].from++;
      if(fault==='role')ix.rows[0].terms[0].role='sense';
      if(fault==='quote')ix.rows[0].text='Boil water';
      expect(()=>exportNetwork(ix)).toThrow();
    }
  });
});
