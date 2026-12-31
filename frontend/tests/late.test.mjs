import { test } from 'node:test';
import assert from 'node:assert/strict';
import { countedLess, isLate, lateText } from '../src/late.ts';

test('MODIS far above one scale is only told after 2022, and only with enough hot spots', () => {
  assert.equal(isLate('2026-11-01', 5444, 777), true);
  assert.equal(isLate('2020-11-01', 5444, 777), false);
  assert.equal(isLate('2026-11-01', 40, 2), false);
  assert.equal(isLate('2026-11-01', 5444, 5000), false);
  assert.equal(isLate('2026-11-01', null, 10), false);
});

test('the sentence gives both figures and proves nothing', () => {
  const text = lateText(5444, 777);
  assert.match(text, /5,444 hot spots, 7 times as many/);
  assert.match(text, /does not prove that less burned/);
  assert.doesNotMatch(lateText(80, 0), /times as many/);
});

test('a headline speaks of hot spots and not of fire where the scale may be too low', () => {
  assert.equal(countedLess('had far less fire than usual'), 'had far fewer hot spots than usual, on one scale');
  assert.equal(countedLess('had the least fire on record'), 'had the fewest hot spots on record, on one scale');
  assert.equal(countedLess('was close to normal'), 'was close to normal');
});
