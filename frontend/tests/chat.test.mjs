import assert from 'node:assert/strict';
import { test } from 'node:test';
import { factsOf, greetingAt, helloAt, idleMood, inFull, saidAfter, timeToSay, whyNoAnswer } from '../src/chat.ts';

const DAY = {
  where: 'Odisha', within: 'India', since: '2012', rating: { name: 'High', share: 88.7 }, twoWeeks: 'The two weeks around it had more fire than usual.',
  counts: [{ name: 'MODIS', value: 12, says: 'seen from Terra and Aqua', none: '' }, { name: 'VIIRS', value: null, says: '', none: 'VIIRS was not flying yet' }],
  detail: { available: true, day: '2026-06-13', places: [{ name: 'Odisha', share: 100 }], cells: [], hours: [], strongest: null, night_percent: 20 }, stands: [], facts: [['In 2026', 'Number 3 of 300 known days']],
  hours: ['1:00 AM 4'], zone: 'India', weather: { available: true, warmest_c: 39, coolest_c: null, usual_warmest_c: 36, rain_mm: 0, rain_week_mm: 1, humidity_percent: 40, wind_kmh: 9, source: 'NASA POWER' },
  reasons: [{ key: 'forest', name: 'Forest fires', text: 'Dry leaves burn.', states: ['Odisha'], share: 100 }], news: null, around: [['June 12', '3']], years: [['2026', '12']] };

test('the facts say what the page shows and nothing that is missing', () => {
  const text = factsOf(DAY);
  for (const part of ['Odisha, in India', 'High', 'This day had more fire than 88 of every 100 days since 2012', 'number 3 of 300 known days, so 2 of them had more fire', 'MODIS: 12 hot spots', 'VIIRS: VIIRS was not flying yet.', 'warmest 39 °C', 'rain that day 0 mm', 'forest fires, in Odisha', 'no story is shown', '2026 about 12', 'June 12 about 3']) assert.ok(text.includes(part), part);
  assert.ok(!text.includes('coolest') && !text.includes('MADE UP') && !text.includes('undefined') && !text.includes('null'));
  assert.match(factsOf({ ...DAY, made_up: true, weather: null, rating: null }), /MADE UP[\s\S]*Weather: not known/);
});

test('the rating cannot be read as a number of days with fire', () => {
  const line = factsOf({ ...DAY, rating: { name: 'Very high', share: 99.98 } }).split('\n').find(text => text.startsWith('Fire rating'));
  assert.equal(line, 'Fire rating: Very high. This day had more fire than 99 of every 100 days since 2012. That compares how much burned. It does not say on how many days there was fire.');
});

test('one scale is given as a rounded estimate, and a reason only as a guess', () => {
  const rice = { key: 'rice', name: 'Rice straw burned after the harvest', text: 'Farmers burn the straw.', states: ['Punjab'], share: 100 };
  const text = factsOf({ ...DAY, counts: [...DAY.counts, { name: 'One scale', value: 933.5, says: 'every camera counted as MODIS would count', none: '' }], reasons: [rice, { ...rice, key: 'unknown', name: 'No usual reason is known', share: .4 }] });
  assert.match(text, /One scale: an estimate of about 934 \(/); assert.match(text, /MODIS: 12 hot spots/);
  assert.match(text, /only a guess from the place and the month: rice straw burned after the harvest, in Punjab\. All of the day's fire was in these places\. Nobody saw/);
  assert.ok(!/933\.5|100% of the fire|One scale: [^\n]*hot spots/.test(text)); assert.match(text, /Reason not known for the fire in Punjab/);
});

test('every other day on one scale is a rounded estimate too', () => {
  const text = factsOf({ ...DAY, facts: [['Against the day before', 'Up from 545.8 to 933.5']], around: [['November 3', '545.8'], ['November 4', '933.5'], ['November 5', '0'], ['November 6', 'not known'], ['November 7', '0.4']], years: [['2019', '1,204'], ['2020', '933.5']] });
  assert.match(text, /More fire on this day: about 934 on one scale, against about 546 on the day before\. Both are estimates\./);
  assert.match(text, /all of them estimates that nobody counted: November 3 about 546, November 4 about 934, November 5 0, November 6 not known, November 7 less than 1\./);
  assert.match(text, /all of them estimates that nobody counted: 2019 about 1204, 2020 about 934\./); assert.ok(!/545\.8|933\.5/.test(text));
});

test('every place and share says what it is compared with', () => {
  assert.equal(inFull('Number 1 of 30 days, with 12% of the month’s fire'), 'This day had the most fire of 30 days, with 12% of the month’s fire');
  assert.equal(inFull('Number 2 of 21 years'), 'Counted from the most fire, this day is number 2 of 21 years, so 1 of them had more fire');
  assert.equal(inFull('Down from 1,204 to 77'), 'Less fire on this day: about 77 on one scale, against about 1204 on the day before. Both are estimates');
  assert.equal(inFull('It had only 14% of the fire of a usual November 8.'), 'It had 86% less fire than a usual November 8, which is 14% of the usual amount.');
  for (const same of ['It had 1.8 times as much fire as a usual November 4.', 'About the same', 'Outside the fire season', 'It had the most fire since November 6, 2019.']) assert.equal(inFull(same), same);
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

test('its emoji fits the hour, and is not always a smile', () => {
  assert.deepEqual([23, 6, 13, 19].map(helloAt), ['Hello! 👋', 'Good morning! ☀️', 'Good afternoon! 👋', 'Good evening! 🌙']);
});
