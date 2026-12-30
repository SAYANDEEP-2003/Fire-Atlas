import assert from 'node:assert/strict';
import { test } from 'node:test';
import { factsOf, whyNoAnswer } from '../src/chat.ts';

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
