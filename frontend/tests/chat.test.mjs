import assert from 'node:assert/strict';
import { test } from 'node:test';
import { factsOf, greetingAt, idleMood, saidAfter, timeToSay, whyNoAnswer } from '../src/chat.ts';

const DAY = {
  where: 'Odisha', within: 'India', since: '2012', rating: { name: 'High', share: 88.7 }, twoWeeks: 'The two weeks around it had more fire than usual.',
  counts: [{ name: 'MODIS', value: 12, says: 'seen from Terra and Aqua', none: '' }, { name: 'VIIRS', value: null, says: '', none: 'VIIRS was not flying yet' }],
  detail: { available: true, day: '2026-06-13', places: [{ name: 'Odisha', share: 100 }], cells: [], hours: [], strongest: null, night_percent: 20 }, stands: [], facts: [['In 2026', 'Number 3 of 300 known days']],
  hours: ['1:00 AM 4'], zone: 'India', weather: { available: true, warmest_c: 39, coolest_c: null, usual_warmest_c: 36, rain_mm: 0, rain_week_mm: 1, humidity_percent: 40, wind_kmh: 9, source: 'NASA POWER' },
  reasons: [{ key: 'forest', name: 'Forest fires', text: 'Dry leaves burn.', states: ['Odisha'], share: 100 }], news: null, around: [['June 12', '3']], years: [['2026', '12']] };

test('the facts say what the page shows and nothing that is missing', () => {
  const text = factsOf(DAY);
  for (const part of ['Odisha, in India', 'High', 'more fire than on 88 of every 100 days', 'MODIS: 12 hot spots', 'VIIRS: VIIRS was not flying yet.', 'warmest 39 °C', 'rain that day 0 mm', 'Forest fires', 'no story is shown', '2026 12']) assert.ok(text.includes(part), part);
  assert.ok(!text.includes('coolest') && !text.includes('MADE UP') && !text.includes('undefined') && !text.includes('null'));
  assert.match(factsOf({ ...DAY, made_up: true, weather: null, rating: null }), /MADE UP[\s\S]*Weather: not known/);
});

test('the facts never get longer than the server takes', () => {
  const items = Array.from({ length: 9 }, (_, i) => ({ title: `Fire ${i} `.repeat(30), outlet: 'Paper', day: '2026-06-13', summary: 'word '.repeat(200), url: '' }));
  const text = factsOf({ ...DAY, news: { available: true, items }, years: Array.from({ length: 400 }, (_, i) => [String(2000 + i), '123,456']) });
  assert.ok(text.length <= 6000 && text.endsWith('\n'));
});

test('a missing answer is told plainly', () => {
  assert.match(whyNoAnswer('busy'), /in a minute/);
  assert.match(whyNoAnswer(undefined), /did not answer/);
});

test('an answer is said word by word, and to its end', () => {
  const text = 'It was  a hot day.\nPlants were dry.';
  assert.equal(text.slice(0, saidAfter(text, 0)), 'It');
  const steps = Array.from({ length: 40 }, (_, i) => text.slice(0, saidAfter(text, i * 20)));
  assert.ok(steps.every((said, i) => !i || said.startsWith(steps[i - 1])) && steps.every(said => /\S$/.test(said)));
  assert.equal(saidAfter(text, timeToSay(text)), text.length);
  assert.equal(saidAfter('', 0), 0);
});

test('a long answer does not take longer than nine seconds', () => {
  assert.ok(timeToSay('Yes.') < 200);
  assert.equal(timeToSay('word '.repeat(900)), 9000);
});

test('the flame sleeps only after a long quiet time', () => {
  assert.deepEqual([0, 39_999, 40_000, 9e6].map(idleMood), ['waving', 'waving', 'sleeping', 'sleeping']);
});

test('the flame greets by the hour', () => {
  assert.deepEqual([4, 5, 11, 12, 16, 17, 21, 22].map(greetingAt), ['Hello', 'Good morning', 'Good morning', 'Good afternoon', 'Good afternoon', 'Good evening', 'Good evening', 'Hello']);
});
