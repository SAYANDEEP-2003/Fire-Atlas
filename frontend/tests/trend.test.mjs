import { test } from 'node:test';
import assert from 'node:assert/strict';
import { trendOf, trendText } from '../src/trend.ts';

const years = values => values.map((value, i) => ({ year: 2001 + i, value }));

test('a steady rise is found, with its size', () => {
  const trend = trendOf(years(Array.from({ length: 25 }, (_, i) => 1000 + 10 * i)));
  assert.ok(Math.abs(trend.percent - 10 / 1120 * 100) < 1e-9 && trend.p < .001);
  assert.match(trendText(trend), /From 2001 to 2025, one scale shows about 0\.9% more each year\./);
});

test('years that only go up and down have no trend', () => {
  const trend = trendOf(years([5, 9, 4, 8, 6, 7, 5, 9, 4, 8, 6, 7].map(n => n * 100)));
  assert.ok(trend.p > .5);
  assert.match(trendText(trend), /^No clear trend/);
});

test('the figures agree with a calculation by other means', () => {
  // Kendall's S of these twelve years is 44, and its variance 12 * 11 * 29 / 18. So z = 43 / 14.583 and p = 0.00319.
  assert.ok(Math.abs(trendOf(years([2, 1, 5, 3, 8, 4, 6, 12, 7, 10, 9, 11])).p - .0031920) < 1e-5);
});

test('one extreme year does not make a trend, and too few years say nothing', () => {
  const flat = [100, 104, 98, 101, 103, 99, 102, 97, 100, 103, 5000];
  assert.ok(Math.abs(trendOf(years(flat)).percent) < 1);
  assert.equal(trendOf(years(flat.slice(0, 9))), null);
  assert.match(trendText(trendOf(years([0, 0, 0, 0, 0, 0, 0, 0, 0, 3]))), /too little fire/);
});
