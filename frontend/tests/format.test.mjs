import assert from 'node:assert/strict';
import { test } from 'node:test';
import { rampColor, share } from '../src/colors.ts';
import { addDays, compact, dateIndex, dateName, daysBetween, number, parseBounds, rankName, signed } from '../src/format.ts';

test('typed edges are checked before they are used', () => {
  assert.deepEqual(parseBounds('73, 28, 78, 33'), [73, 28, 78, 33]);
  assert.deepEqual(parseBounds('-10.5 -5 0 5'), [-10.5, -5, 0, 5]);
  for (const wrong of ['', '5', '1,2,3', '95, 10', '10, 190', 'a,b,c,d', '78,28,73,33', '73,33,78,28', '-200,0,0,10']) assert.equal(typeof parseBounds(wrong), 'string');
});
test('a latitude and a longitude choose the square of one degree around them', () => {
  assert.deepEqual(parseBounds('20.5, 85.5'), [85, 20, 86, 21]);
  assert.deepEqual(parseBounds('-90 180'), [179, -90, 180, -89]);
});
test('numbers read well, and a missing number is not a zero', () => {
  assert.equal(number(12345.6), '12,346');
  assert.equal(number(null), '–');
  assert.equal(signed(5.4), '+5%');
  assert.equal(signed(-5.4), '−5%');
  assert.equal(signed(0.2), '0%');
});
test('small steps of an axis stay apart', () => {
  assert.deepEqual([0, .2, .25, 1, 1.5, 2, 9.96].map(compact), ['0', '0.2', '0.25', '1', '1.5', '2', '10']);
  assert.deepEqual([10.4, 999, 1500, 2_000_000].map(compact), ['10', '999', '1.5K', '2M']);
});
test('days count both ends', () => {
  assert.equal(daysBetween('2024-02-28', '2024-03-01'), 3);
  assert.equal(addDays('2024-02-28', 2), '2024-03-01');
});
test('dates of the year do not depend on leap years', () => {
  assert.equal(dateName('03-04'), '4 March');
  assert.equal(dateIndex('2024-12-31'), 364);
  assert.equal(dateIndex('2023-12-31'), 364);
  assert.equal(dateIndex('2024-02-29'), dateIndex('2024-02-28'));
});
test('a place among other years is said in words', () => {
  assert.equal(rankName(50), 'about usual');
  assert.equal(rankName(100), 'more than nearly every other year');
  assert.equal(rankName(null), 'cannot be compared yet');
});
test('ramps start and end on their own colours', () => {
  assert.equal(rampColor(['#000000', '#ffffff'], 0), 'rgb(0,0,0)');
  assert.equal(rampColor(['#000000', '#ffffff'], 1), 'rgb(255,255,255)');
  assert.equal(share(25, 100), 0.5);
  assert.equal(share(5, 0), 0);
});
