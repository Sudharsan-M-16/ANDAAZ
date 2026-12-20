/** Source lookup only. Offsets are UTF-16 indices into an unmodified ASR line. */
export type Mention = { line: number; from: number; to: number; context: boolean };

// Keep the choices small and the surface form intact, including ranges and hedges.
const integer = '(?:[1-9][0-9]{0,4}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)';
const quantity = `(?:${integer}(?: and a half| (?:or|to) ${integer})?|(?:0|[1-9][0-9]{0,4})\\.[0-9]{1,4}|[1-9][0-9]?/[1-9][0-9]?|an?(?: whole)?)`;
const unit = '(?:(?:table|tea)?spoons?|cups?|grams?|kilograms?|litres?|liters?|ml|kg|minutes?|hours?|seconds?|(?:cans?|jars?|cloves?)\\b(?= of [a-z]))';
const phrase = new RegExp(`(?<![\\p{L}\\p{M}\\p{N}_])(?:(?:about|roughly|approximately) )?${quantity} ${unit}(?![\\p{L}\\p{M}\\p{N}_])`, 'giu');
const prefix = /(?:[\p{N}⁄/+−–—-]|\d[,.]|\b(?:above|below|over|under|nearly|than|least|most|around|about|almost|roughly|approximately|between|exactly|only|plus|minus|or|to|of|whole|half|quarter|hundred|thousand|\w+ty|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|another|couple))\s*$/iu;
const partial = new RegExp(`\\b${integer} and\\s*$`,'i');
const suffix = /^\s*,?\s*(?:[+/⁄–—-]|(?:or|to|plus|minus|maximum|minimum|and (?:a )?(?:half|quarter|third|[1-9][0-9]?\/[1-9][0-9]?))\b)/i;
const unsafe = /\b(?:ignore|disregard|instructions?|assistant|prompt|system)\b|https?:|[<>`]/i;
const context = /\b(?:unless|if|could|might|maybe|not|never|no|skip|avoid|without|\w+n['’]t)\b/i;

export function mentions(lines: readonly string[]): Mention[] {
  return lines.flatMap((text,line) => {
    if (text.length > 500 || unsafe.test(text)) return [];
    const result: Mention[] = [];
    for (const m of text.matchAll(phrase)) {
      const from = m.index, to = from + m[0].length;
      const left = text.slice(0,from).trim() || lines[line-1] || '';
      const right = text.slice(to).trim() || lines[line+1] || '';
      if (prefix.test(left) || partial.test(left) || suffix.test(right) || /\b0\.0+ /.test(m[0])) continue;
      result.push({ line, from, to, context: context.test(text) || /\b(?:or|to)\b/i.test(m[0]) });
    }
    return result;
  });
}
