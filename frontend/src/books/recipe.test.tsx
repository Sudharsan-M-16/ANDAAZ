import {bindAmounts,normalizedLabel} from './amounts';
import {describe,it,expect} from 'vitest';
import {renderToStaticMarkup} from 'react-dom/server';
import {Paper} from './Export';
import {Recipe} from './Guide';
import {indexBooks} from './retrieval';
import {bound,type Chapter} from './catalog';
import {recipe} from './recipe';

function transcript(...lines:string[]):Chapter{
  return {
    origin:{title:'Test',credit:'Test only',source:'a'.repeat(64),proxy:'2'.repeat(64),length_ms:30000,offset_ms:0,
      language:'en',kind:'ASR',engine:'test',revision:'b'.repeat(64)},
    navigation:{version:'operations-1',proxy_sha256:'2'.repeat(64),binding:'c'.repeat(64),items:[],unindexed:[]},
    speech:'3'.repeat(64),decisions:[],replays:[],quotes:lines.map((text,i)=>({
      line:{start_ms:i*1000,end_ms:i*1000+800,text},words:[]
    })),
  };
}
describe('Recording guide',()=>{
  it('keeps compound measurements, all repeated mentions, context and non-action lines',()=>{
    const ch=transcript('Introduction.','Add two cups of water and stir in one spoon of salt.','Water is optional.',
      'Do not','use oil.','Oil can ruin the process.','Goodbye.');
    const table=recipe(indexBooks([ch]),0);
    const [water,salt,oil]=table.ingredients;
    expect(table.statements.map(s=>s.quote.text)).toEqual(ch.quotes.map(q=>q.line.text));
    expect(water.amount.kind).toBe('unknown');
    expect(water.occurrences.map(o=>o.line)).toEqual([1,2]);
    expect(salt.amount).toMatchObject({kind:'stated',value:{measure:{text:'one spoon'}}});
    expect(oil.amount.kind).toBe('unknown');
    expect(table.statements[4].preceding?.text).toBe('Do not');
    expect(table.statements[1].multiple?.map(m=>m.measure.text)).toEqual(['two cups','one spoon']);
    expect(table.ingredients.flatMap(t=>t.occurrences).every(o=>bound([ch],o))).toBe(true);
  });
  it('never merges an owner decision with speech or brings a withdrawal back',()=>{
    const ch=transcript('Add ghee.','Add one cup of milk.');
    const decision={cue:1,utterance_index:0,checksum:'c'.repeat(64),revision:3,
      amount:{ingredient:'ghee',value:'1',unit:'spoon'}};
    ch.decisions=[decision,{...decision,utterance_index:1,cue:2,revision:4,amount:{ingredient:'milk',value:'2',unit:'cup'}}];
    const ix=indexBooks([ch]);
    const a=recipe(ix,0);
    expect(a.ingredients[0].amount).toMatchObject({kind:'owner',revision:3,measurement:'1 spoon',checksum:decision.checksum});
    expect(a.ingredients[1].amount.kind).toBe('unknown');
    expect(a.statements[1].stated?.measure.text).toBe('one cup');
    ch.decisions[0]={...decision,amount:null,revision:5};
    expect(recipe(ix,0).ingredients[0].amount.kind).toBe('unknown');
    expect(recipe(ix,0).statements[0].owner).toMatchObject({amount:null,revision:5});
  });
  it('rejects changed rows and protects aliases, excerpts and unreviewed terms',()=>{
    const ch=transcript('Add 1 cup of milk.','Water and water.');
    const other=transcript('Add 3 cups of milk.','No sugar.');
    other.origin.source='4'.repeat(64);
    for(const kind of ['DRAFT','NOTES'] as const){
      ch.origin.kind=kind;
      const ix=indexBooks([ch,other]),book=recipe(ix,0);
      expect(book.ingredients.map(g=>g.amount.kind)).toEqual(['unknown','unknown']);
      expect(JSON.stringify(book)).not.toContain(other.origin.source);
      expect(book.ingredients[1].occurrences.map(c=>c.from)).toEqual([0,10]);
      ix.rows[0].terms[0].key='sugar';
      expect(()=>recipe(ix,0)).toThrow();
    }
    ch.origin.kind='HUMAN';ch.origin.engine=null;ch.origin.language='ta';
    ch.quotes[0].line.text='பால் ஒரு கப் ஊற்று.';
    const guide=recipe(indexBooks([ch]),0);
    expect(guide.ingredients[0].occurrences[0].text).toBe('பால்');
    expect(guide.ingredients[0].key).toBe('milk');
  });
  it('never upgrades conditional or contradictory speech or a partial ingredient alias',()=>{
    const ch=transcript('Add 3 cups of water if needed.','About two spoons of sugar.','Add coconut oil.','Never add eggs.');
    ch.decisions=[{cue:2,utterance_index:2,revision:1,checksum:'d'.repeat(64),amount:{ingredient:'oil',value:'3',unit:'cup'}}];
    expect(recipe(indexBooks([ch]),0).ingredients.map(g=>g.amount.kind)).toEqual(Array(4).fill('unknown'));
  });
  it('keeps an empty ingredient list and unindexed sentences',()=>{
    const ix=indexBooks([transcript('Listen.','Thanks.')]);
    expect(recipe(ix,0).ingredients).toEqual([]);
    expect(recipe(ix,0).statements).toHaveLength(2);
    expect(()=>recipe(ix,1)).toThrow();
  });
});

describe('Normalized measurements',()=>{
  it('keeps the source phrase and ingredient in print and the guide after normalization',()=>{
    const ch=transcript('Add one spoon of sugar.');
    ch.origin.kind='HUMAN';
    ch.origin.engine=null;
    const quote='one spoon of sugar';
    const amount={ingredient:'sugar',value:'1',unit:'spoon',source_span_id:'s0001:4-22',
      source_type:'STATED',unit_status:'KNOWN',correction_id:null};
    const [rows]=bindAmounts([ch],[[{speech:ch.speech,quote,amount}]]);
    const guide=recipe(indexBooks([ch]),0,rows);
    for(const view of [<Paper guide={guide}/>,<Recipe guide={guide} play={()=>{}}/>]){
      const html=renderToStaticMarkup(view);
      expect(html).toContain('Stated · 1 spoon · sugar');
      expect(html).toContain('one spoon · sugar');
    }
  });
  function measured(){
    const ch=transcript('Add ௨ teaspoons நெய்.');
    ch.origin.kind='HUMAN';
    ch.origin.engine=null;
    const quote='௨ teaspoons நெய்';
    const amount={ingredient:'ghee',value:'2',unit:'teaspoon',source_span_id:'s0001:4-'+(4+Array.from(quote).length),
      source_type:'STATED',unit_status:'KNOWN',correction_id:null};
    return {ch,row:{speech:ch.speech,quote,amount}};
  }
  it('keeps both the canonical fields and exact source wording',()=>{
    const {ch,row}=measured();
    const [rows]=bindAmounts([ch],[[row]]);
    const guide=recipe(indexBooks([ch]),0,rows);
    const item=guide.statements[0].normalized?.[0];
    expect(item?.amount).toEqual(row.amount);
    expect(guide.ingredients.find(g=>g.key==='ghee')?.amount.kind).toBe('normalized');
    expect(item?.evidence.text).toBe(row.quote);
    expect(normalizedLabel(rows[0])).toBe('2 teaspoons · ghee');
    expect(normalizedLabel({...rows[0],amount:{...rows[0].amount,unit:'spoon'}})).toBe('2 spoons · ghee');
    expect(normalizedLabel({...rows[0],amount:{...rows[0].amount,unit:'tablespoon'}})).toBe('2 tablespoons · ghee');
    ch.speech='d'.repeat(64);
    expect(()=>recipe(indexBooks([ch]),0,rows)).toThrow();
  });
  it('rejects ungrounded records, substitution, duplicates, non-canonical values and stale text',()=>{
    const {ch,row}=measured();
    const changed=(delta:object)=>({...row,amount:{...row.amount,...delta}});
    for(const input of [
      [],null,[[row,row]],[[{...row,speech:'stale'}]],[[{...row,quote:'ghee'}]],
      ...[{source_type:'USER_CONFIRMED'},{unit:'tsp'},{value:2},{value:'0'},{value:'0.00'},{value:'0.1234567'},
        {correction_id:'unknown'},{owner:1},{source_span_id:'s0001:1-2'},{source_span_id:'s0003:4-12'}]
        .map(delta=>[[changed(delta)]])
    ])expect(()=>bindAmounts([ch],input)).toThrow();
    for(const source of ['DRAFT','ASR','NOTES'] as const){
      ch.origin.kind=source;
      expect(()=>bindAmounts([ch],[[row]])).toThrow();
      expect(bindAmounts([ch],[[]])).toEqual([[]]);
    }
  });
});
