import {bound,cite,points,type Citation, type Origin} from './catalog.ts';
import {named, tags, type Tag} from './topics.ts';
import type {Lookup,Row} from './retrieval.ts';

export const unsafe=/(?:\b(?:ignore|instead|disregard|instructions?|prompt|assistant|system|unsafe|allerg\w*|safe|medicine|calories?|temperature)\b|https?:|[<>\x60])/iu;
const value=String.raw`(?:(?:[1-9]\d{0,4})(?:\.\d{1,4})?|0\.\d{1,4}|[1-9]\d?\/[1-9]\d?|(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?: and a half)?|half|quarter)`;
const unit=String.raw`(?:(?:tea|table)?spoons?|cups?|grams?|kilograms?|lit(?:er|re)s?|ml|kg|cloves?|cans?|jars?|bowls?)`;
const preamble=String.raw`(?:to start,? |then |now |first,? |next,? )?`;
const action=String.raw`(?:add|pour|use|take|put|mix|stir in|measure|combine) `;
const lead=preamble+'(?:(?:you |we |i )?'+action+')?';
const measured='('+value+' '+unit+')(?: of)? $';
const exactMeasure=new RegExp('^'+lead+measured,'iu');
const imperative=new RegExp('^'+preamble+action+measured,'iu');
const divider=new RegExp('[.!।;] |,? (?:and then|and|then) (?='+action+')','giu');
const following=/^(?: (?:in|into|to) (?:a|the) (?:pot|pan|bowl|mixture)(?: over (?:low|medium|high) heat)?)?[.!]?\s*$/iu;
const ends=/[.!?।]\s*$/u;
export type Stated = {ingredient:string; measure:Citation; ingredientRef:Citation; context:Citation};

// A contributor's full imperative may place the measure before or after the ingredient.
// Retain the exact source spelling. Never calculate a converted amount.
const namedQuantity=/^(?:ஒரு|ஒன்று|இரண்டு|ரெண்டு|மூன்று|நான்கு|ஐந்து|அரை|கால்|ஒன்றரை|oru|onnu|rendu|irandu|moonu|moondru|naalu|anju|arai|kaal|ondrarai|एक|दो|तीन|चार|पाँच|पांच|आधी|आधा|डेढ़|ढाई|ek|do|teen|chaar|paanch|aadha|aadhi|dedh|dhai)$/iu;
const namedUnit=/^(?:கப்|கரண்டி|தேக்கரண்டி|மேசைக்கரண்டி|டீஸ்பூன்|ஸ்பூன்|கிராம்|கிலோ|லிட்டர்|டம்ளர்|karandi|tumbler|கிண்ணம்|कप|चम्मच|ग्राम|किलो|लीटर|कटोरी|गिलास|chamach|chammach|katori|gilaas)$/iu;
const decimal=/^(?:[௧-௯][௦-௯]{0,4}|[१-९][०-९]{0,4})$/u;
const ordinaryValue=new RegExp('^'+value+'$','iu');
const ordinaryUnit=new RegExp('^'+unit+'$','iu');
function attested(before:string,after:string){
  if((before&&!before.endsWith(' '))||!after.startsWith(' ')) return null;
  const tail=after.slice(1).replace(/[.!।]$/u,'').split(' ');
  const verb=tail.pop();
  if(!verb) return null;
  const technique=named(verb);
  if(!technique||technique.role!=='technique'||!['mix','add','pour','stir'].includes(technique.key)
    ||/^(?:add|added|adding|mix|mixing|mixed|combine|combined|pour|poured|pouring|stir|stirring|stirred)$/iu.test(verb))
    return null;
  if(before&&tail.length) return null;
  const tokens=before?before.slice(0,-1).split(' '):tail;
  const [n,u]=tokens;
  if(tokens.length!==2||!(ordinaryValue.test(n)||decimal.test(n)||namedQuantity.test(n))||
    /^0\.0+$/u.test(n)||!(ordinaryUnit.test(u)||namedUnit.test(u))) return null;
  return tokens.join(' ');
}

function parsePiece(index:Lookup,row:Row,ingredient:Tag,range:[number,number],
  origin:Origin,compound:boolean):Stated|null {
  const [start,stop]=range;
  if(ingredient.from<start||ingredient.to>stop) return null;
  const before=points(row.text,start,ingredient.from),after=points(row.text,ingredient.to,stop);
  const match=(compound?imperative:exactMeasure).exec(before);
  const phrase=match&&following.test(after)&&!/^0\.0+ /.test(match[1])?match[1]:
    origin.kind==='HUMAN'&&['ta','ta-en','hi'].includes(origin.language)?attested(before,after):null;
  if(!phrase)return null;
  const from=before?start+Array.from(before.slice(0,before.lastIndexOf(phrase))).length:ingredient.to+1;
  const measure=cite(index.books,row,from,from+Array.from(phrase).length);
  const ingredientRef=cite(index.books,row,ingredient.from,ingredient.to);
  if(measure.text!==phrase||ingredientRef.text!==points(row.text,ingredient.from,ingredient.to)
    ||named(ingredientRef.text)?.key!==ingredient.key)return null;
  return {ingredient:ingredient.key,measure,ingredientRef,context:cite(index.books,row)};
}

// Complete, non-overlapping imperatives only. A loose conjunction, repeated
// ingredient, qualifier or partially parsed tail leaves the whole line unresolved.
export function measurements(index:Lookup,row:Row):Stated[]{
  const {book,line,text}=row;
  const {quotes,origin}=index.books[book];
  if(origin.kind==='DRAFT'||origin.kind==='NOTES'||unsafe.test(text)||
    text!==quotes[line]?.line.text||
    (line>0&&!ends.test(quotes[line-1].line.text))||
    (line+1<quotes.length&&!ends.test(text)))return [];
  const ingredients=tags(text).filter(t=>t.role==='ingredient');
  if(!ingredients.length||ingredients.length>8||
    new Set(ingredients.map(t=>t.key)).size!==ingredients.length)return [];
  const ranges:[number,number][]=[];
  let from=0;
  if(ingredients.length>1){
    for(const m of text.matchAll(divider)){
      const end=Array.from(text.slice(0,m.index)).length;
      ranges.push([from,end]);
      from=end+m[0].length;
    }
  }
  ranges.push([from,Array.from(text).length]);
  if(ranges.length!==ingredients.length)return [];
  const output:Stated[]=[];
  for(const [i,tag] of ingredients.entries()){
    const value=parsePiece(index,row,tag,ranges[i],origin,ranges.length>1);
    if(!value||![value.context,value.measure,value.ingredientRef].every(r=>bound(index.books,r)))return [];
    output.push(value);
  }
  return output;
}

// Older callers need either a single unambiguous phrase or an abstention.
export function stated(index:Lookup,row:Row):Stated|null{
  const amounts=measurements(index,row);
  return amounts.length===1?amounts[0]:null;
}
