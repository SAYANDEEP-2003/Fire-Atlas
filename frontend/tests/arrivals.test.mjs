import assert from 'node:assert/strict';
import { test } from 'node:test';
import { arrivals } from '../src/arrivals.ts';

const records = [{ satellite: 'Suomi NPP', first: '2012-01-20' }, { satellite: 'NOAA-20', first: '2018-04-01' }];
const years = (first, last) => Array.from({ length: last - first + 1 }, (_, i) => String(first + i));
const width = item => item.name.length * 6;

test('no satellite is marked in a year in which it did not start', () => {
  for (const first of [2024, 2023, 2019]) assert.deepEqual(arrivals(records, years(first, 2026)), []);
  assert.deepEqual(arrivals(records, years(2017, 2026)).map(item => [item.year, item.name]), [['2018', 'NOAA-20']]);
  assert.deepEqual(arrivals(records, years(2001, 2026)).map(item => item.name), ['Suomi NPP', 'NOAA-20']);
});

test('two names never lie over each other, on a phone either', () => {
  for (const [a, b] of [['2012', '2012'], ['2012', '2013'], ['2012', '2014'], ['2012', '2018']]) for (const first of [2001, 2010, 2012]) for (const last of [2014, 2018, 2030]) {
    const list = years(first, last), made = arrivals([{ ...records[0], first: a }, { ...records[1], first: b }], list);
    assert.equal(new Set(made.map(item => item.year)).size, made.length);
    for (const wide of [250, 390, 1100]) for (const one of made) for (const two of made) if (one !== two && one.row === two.row) {
      const apart = Math.abs(list.indexOf(one.year) - list.indexOf(two.year)) * wide / list.length;
      assert.ok(apart >= (width(one) + width(two)) / 2, `${a} ${b} ${first} ${last} ${wide}`);
    }
  }
});
