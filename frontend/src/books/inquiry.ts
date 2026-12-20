/** Ask for a source passage, never a generated substitute for it. */
import {bound,cite,points,type Citation} from './catalog.ts';
import {measurements,unsafe} from './measurements.ts';
import {network,type Passage,type Mention} from './network.ts';
import {ask,type Lookup,type Answer} from './retrieval.ts';
import {named,norm} from './topics.ts';

export type Fragment = {quote:Citation; prior?:Citation; details:Citation[]};
type Intent = 'lines'|'before'|'after'|'near'|'cue'|'wording';
export type Passages = {kind:'passages';intent:Intent;results:Fragment[];anchor?:Fragment};
export type Response = Answer|Passages;
const unknown=(reason='No clear source passage for that question.'):Answer=>({kind:'unknown',reason});

function parse(q:string):{intent:Intent;node:string}|undefined{
  const patterns:[Intent,RegExp][]=[
    ['lines',/^what (?:did (?:they|the cook|the speaker) say|(?:is|was) said) about (?:the )?(.+)$/u],
    ['lines',/^(.+) (?:பற்றி என்ன சொன்னார்கள்|के बारे में क्या कहा|pathi enna sonnanga)$/u],
    ['before',/^what (?:did (?:they|the cook) say|(?:is|was) said) (?:just )?before (?:the )?(.+)$/u],
    ['after',/^what (?:did (?:they|the cook) say|(?:is|was) said) (?:just )?after (?:the )?(.+)$/u],
    ['near',/^(?:what|which) ingredients? (?:are|is) mentioned with (.+)$/u],
    ['cue',/^what cue is mentioned for (?:the )?(.+)$/u],
    ['wording',/^what amount (?:is|was) mentioned for (?:the )?(.+)$/u]
  ];
  for(const [intent,re] of patterns){
    const match=re.exec(q);
    if(!match)continue;
    const term=named(match[1]);
    if(!term||((intent==='wording'||intent==='cue')&&term.role!=='ingredient')||
      (intent==='near'&&term.role!=='technique'))return;
    return {intent,node:term.role+':'+term.key};
  }
}

function related(p:Passage,matches:Mention[],intent:'near'|'cue'){
  const details:Citation[]=[];
  for(const m of p.mentions){
    if(!matches.some(a=>a.phrase===m.phrase))continue;
    if(intent==='near'){
      if(m.node.startsWith('ingredient:'))details.push(m.span);
    }else if(m.node.startsWith('sense:')||m.node==='technique:brown'){
      const prefix=points(p.quote.text,0,m.span.from).split(/[,;.!?।]/u).at(-1)??'';
      if(/\b(?:till|until|once|when)\b/iu.test(prefix))details.push(m.span);
    }
  }
  return details;
}

// Verbatim wording only. Deliberately keep approximations and first-person habits
// out of structured amounts, even when the phrase contains a number.
const amount=/(?:^|[.!?,]\s+|^(?:pour|add|stir in|use|take) )((?:i (?:usually|normally|typically) use|about|around|approximately) (?:a(?: whole)?|an|one|two|three|four|half a|[1-9]\d?) (?:cups?|teaspoons?|tablespoons?|spoons?|grams?|cans?|cloves?|bowls?|jars?) of )$/iu;
function wording(index:Lookup,p:Passage,matches:Mention[]){
  const result:Citation[]=[];
  const q=p.quote, row=index.rows.find(r=>r.book===q.book&&r.line===q.line);
  if(!row||p.prior)return result;
  const measured=measurements(index,row);
  for(const {span} of matches){
    const exact=measured.find(m=>m.ingredientRef.from===span.from);
    if(exact){
      result.push(cite(index.books,q,Math.min(exact.measure.from,span.from),Math.max(exact.measure.to,span.to)));
      continue;
    }
    const before=points(q.text,0,span.from),after=points(q.text,span.to);
    const match=amount.exec(before);
    if(!match||!(/^(?:[.!?]|$|,? and (?:add|pour|mix|stir)\b)/iu.test(after)))continue;
    if(/\b(?:if|but|unless|never|not|no|avoid|or|except|without|skip|instead)\b|n['’]t/iu.test(q.text))continue;
    result.push(cite(index.books,q,span.from-Array.from(match[1]).length,span.to));
  }
  return result;
}

function trusted(index:Lookup,book:number,part:Fragment){
  return [part.quote,...part.details,...(part.prior?[part.prior]:[])].every(r=>
    book===r.book&&bound(index.books,r)&&!unsafe.test(r.text));
}

export function inquire(index:Lookup,input:string,book:number):Response{
  const ch=index.books[book];
  if(!ch||!Number.isSafeInteger(book)||input.length>140||
    /[\p{Cc}\p{Cf}]/u.test(input)||unsafe.test(input))return unknown();
  if(ch.origin.kind==='NOTES'||ch.origin.kind==='DRAFT')
    return unknown('These notes or draft words need review. Open the transcript to check them.');
  let passages:Passage[];
  try{
    passages=network(index).lines.filter(p=>p.quote.book===book);
  }catch{
    return unknown('Source references could not be verified.');
  }
  const query=parse(norm(input.trim()).replace(/[?？]$/u,'').trim());
  if(!query)return ask(index,input,book);
  const {intent,node}=query;
  const results:Fragment[]=[];
  for(const p of passages){
    const own=p.mentions.filter(m=>m.node===node);
    if(!own.length)continue;
    const details=intent==='wording'?wording(index,p,own):
      intent==='near'||intent==='cue'?related(p,own,intent):own.map(m=>m.span);
    if(!details.length)continue;
    const row={quote:p.quote,prior:p.prior,details};
    if(!trusted(index,book,row))return unknown();
    results.push(row);
  }
  if(!results.length)return unknown();
  if(intent==='before'||intent==='after'){
    if(results.length!==1)return unknown('More than one line mentions that term. Choose a line in the transcript.');
    const anchor=results[0], other=passages[anchor.quote.line+(intent==='after'?1:-1)];
    if(!other)return unknown('That line is at the boundary of this excerpt.');
    const row={quote:other.quote,prior:other.prior,details:[]};
    if(!trusted(index,book,row))return unknown();
    return {kind:'passages',intent,anchor,results:[row]};
  }
  return {kind:'passages',intent,results};
}
