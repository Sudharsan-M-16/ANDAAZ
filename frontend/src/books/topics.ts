/** Lookup equivalents only. Never render an alias as the speaker's own words. */
import actionNames from '../../../src/andaaz/culinary_terms.json' with { type:'json' };

export type Role = 'ingredient'|'technique'|'sense';
export type Tag = {key:string; role:Role; from:number; to:number};
type Alias = {key:string; role:Role; size:number};

const vocabulary: Record<Role,string[]> = {
  ingredient:[
    'water|தண்ணீர்|தண்ணி|நீர்|thanni|thanneer|paani|pani|पानी',
    'salt|உப்பு|uppu|namak|नमक',
    'sugar|சர்க்கரை|sakkarai|cheeni|chini|चीनी',
    'jaggery|வெல்லம்|vellam|गुड़',
    'ghee|clarified butter|நெய்|nei|ney|घी',
    'oil|எண்ணெய்|எண்ணை|ennai|tel|तेल',
    'coconut oil|தேங்காய் எண்ணெய்|thengai ennai|nariyal ka tel|नारियल का तेल',
    'olive oil|ஆலிவ் எண்ணெய்|जैतून का तेल',
    'coconut milk|தேங்காய் பால்|தேங்காய்ப்பால்|thengai paal|नारियल का दूध',
    'coconut|தேங்காய்|thengai|nariyal|नारियल',
    'milk|பால்|paal|doodh|दूध',
    'garlic|பூண்டு|poondu|poondhu|lahsun|lehsun|लहसुन',
    'onion|onions|வெங்காயம்|vengayam|pyaaz|pyaz|प्याज|प्याज़',
    'ginger|இஞ்சி|inji|adrak|अदरक',
    'chili powder|chilli powder|மிளகாய் தூள்|மிளகாய்த்தூள்|मिर्च पाउडर',
    'chili|chilies|chillies|chilli|மிளகாய்|milagai|mirch|मिर्च',
    'curry powder|கறி மசாலா|करी पाउडर',
    'curry leaves|curry leaf|கறிவேப்பிலை|karuveppilai|करी पत्ता',
    'pepper|மிளகு|milagu|काली मिर्च',
    'red pepper flakes|chilli flakes|chili flakes',
    'eggplant|eggplants|aubergine|brinjal|கத்தரிக்காய்|கத்திரிக்காய்|kathirikai|kathirikkai|बैंगन|baingan',
    'tomato paste|தக்காளி விழுது|टमाटर का पेस्ट',
    'tomato|tomatoes|தக்காளி|thakkali|tamatar|टमाटर',
    'turmeric|மஞ்சள்|manjal|haldi|हल्दी',
    'mustard seeds|mustard seed|கடுகு|kadugu|राई',
    'rice|அரிசி|arisi|chawal|चावल',
    'flour|மாவு|maavu|atta|आटा',
    'cumin|சீரகம்|jeera|जीरा',
    'lentils|dal|dhal|பருப்பு|paruppu|दाल',
    'butter|வெண்ணெய்|vennai|मक्खन',
    'cream cheese|கிரீம் சீஸ்|क्रीम चीज़',
    'yogurt|yoghurt|curd|தயிர்|thayir|dahi|दही',
    'noodles|noodle|நூடுல்ஸ்|नूडल्स',
    'pasta|பாஸ்தா|पास्ता',
    'carrot|carrots|கேரட்|gajar|गाजर',
    'potato|potatoes|உருளைக்கிழங்கு|aloo|आलू',
    'pumpkin|பூசணிக்காய்|kaddu|कद्दू',
    'cardamom|ஏலக்காய்|elaichi|इलायची',
    'cinnamon|பட்டை|dalchini|दालचीनी',
    'fish|மீன்|meen|मछली',
    'egg|eggs|முட்டை|muttai|अंडा',
    'basil','parsley','oregano','spices|மசாலா|मसाले','stock|broth',
  ],
  technique:[
    'add|added|adding',
    'boil|boils|boiling|boiled',
    'simmer|simmering|simmered',
    'stir|stirring|stirred',
    'mix|mixing|mixed|combine|combined',
    'strain|straining|strained|drain|draining|drained',
    'rinse|rinsed|rinsing',
    'pour|poured|pouring',
    'chop|chopped|chopping',
    'slice|sliced|slicing','dice|diced|dicing','grate|grated|grating',
    'heat|heating|heated',
    'brown|browning|browned','cover|covered|covering',
    'cook|cooked|cooking',
    'fry|fried|frying',
    'thicken|thickens|thickening|thickened',
    'roast|roasted|roasting','whisk|whisking|whisked',
    'grind|grinding','knead|kneading',
    'soak|soaked|soaking','serve|served|serving',
  ],
  sense:[
    'sizzle|sizzling|sizzles','pop|popping|pops','splutter|spluttering|splutters',
    'fragrant|aroma|மணம்|खुशबू','smell|smells|வாசனை|गंध',
    'tender|soft|soften|மென்மை|नरम','thick|thicker|கெட்டி|गाढ़ी',
    'dry|drying|dried','golden|golden brown|பொன்னிறம்|सुनहरा',
  ]
};

const words=/[\p{L}\p{N}\p{M}]+/gu;
export function norm(s:string){return s.normalize('NFC').toLowerCase().replace(/[\u200c\u200d]/g,'');}
const aliases=new Map<string,Alias>();
let longest=1;
for(const role of Object.keys(vocabulary) as Role[]){
  for(const group of vocabulary[role]){
    const [key,...terms]=group.split('|');
    const names:Record<string,string[]>=actionNames;
    for(const term of [key,...terms,...(role==='technique'?names[key]??[]:[])]){
      const normalized=norm(term);
      if(aliases.has(normalized)) throw Error('Duplicate search term');
      const size=normalized.split(' ').length;
      aliases.set(normalized,{key,role,size}); longest=Math.max(longest,size);
    }
  }
}

export function named(input:string){return aliases.get(norm(input.trim()).replace(/\s+/gu,' '));}

/** Longest token match. Do not merge terms across punctuation or cooked line breaks. */
export function tags(text:string): Tag[]{
  const tokens=Array.from(text.matchAll(words));
  const found:Tag[]=[];
  for(let i=0;i<tokens.length;i++){
    for(let end=Math.min(i+longest,tokens.length);end>i;end--){
      const a=tokens[i].index,b=tokens[end-1].index+tokens[end-1][0].length;
      const term=named(text.slice(a,b));
      if(term&&term.size===end-i){
        const from=Array.from(text.slice(0,a)).length;
        found.push({key:term.key,role:term.role,from,to:from+Array.from(text.slice(a,b)).length});
        i=end-1; break;
      }
    }
  }
  return found;
}
