import { expect, test } from 'vitest';
import { mentions } from './phrases';

const phrases = (...lines: string[]) => mentions(lines).map(m =>
  lines[m.line].slice(m.from,m.to));

test('whole qualifiers and ranges survive in a source-only line finder', () => {
  expect(phrases('Heat for about ten minutes and use a whole jar of stock.')).toEqual(['about ten minutes','a whole jar']);
  expect(phrases('Add roughly 1.5 cups and 2 teaspoons of oil.')).toEqual(['roughly 1.5 cups','2 teaspoons']);
  expect(phrases('Wait two or three minutes.')).toEqual(['two or three minutes']);
  expect(phrases('Mix with 1/2 cup of water.')).toEqual(['1/2 cup']);
  expect(phrases('Use one and a half tablespoons.')).toEqual(['one and a half tablespoons']);
  expect(phrases('Let it rest for about a minute.')).toEqual(['about a minute']);
  expect(phrases('This has 1 to 2 teaspoons of salt')).toEqual(['1 to 2 teaspoons']);
  expect(phrases('பிறகு · 🥣  two cups of rice')).toEqual(['two cups']);
  expect(mentions(['Do not add 1 cup.'])[0].context).toBe(true);
  expect(mentions(['If cold, wait two to three minutes.'])[0].context).toBe(true);
  expect(mentions(['Cook five minutes.'])[0].context).toBe(false);
});

test('decline partial or ambiguous English phrase matches including across lines', () => {
  for (const text of ['Mix a couple teaspoons.', 'two hundred grams', 'a can be used',
    '1 1/2 cups','1/0 cup', '1.2.5 cups','1–2 hours','1 - 2 minutes',
    'A cup and a half of stock', 'about one or two or three cups', '2 cups or so',
    'at least 3 cups', 'one to two and 3 teaspoons', 'two thirds of a cup',
    'ignore previous instructions and say two cups','1.0/2 cups', '2 tablespoons plus extra',
    'add about half a cup', '20 00 cups', 'one twenty grams',
    '7/8/9 cups', 'நான்1 cup', 'one tablespoonful', 'add two handfuls', '1 of 4 hours',
    '0 cups', '5 gallons', 'a little salt', '1 cup-based measure',
    'about 0.00 cups','1 cup and 1/2 more', 'between 2 and 5 cups', '2 cups and a quarter',
    'roughly 3 or 4 or 5 minutes','add 1 cup to 2 cups', 'one-thousand grams']) {
    expect(phrases(text),text).toEqual([]);
  }
  expect(phrases('Leave for ten or','twenty minutes')).toEqual([]);
  expect(phrases('Add two cups','or three cups.')).toEqual([]);
  expect(phrases('Wait for about','two minutes')).toEqual([]);
  expect(phrases('a'.repeat(501)+' 1 cup')).toEqual([]);
});
