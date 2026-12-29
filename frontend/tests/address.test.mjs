import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readAddress, writeAddress } from '../src/address.ts';

test('a link opens the same page, area and dates', () => {
  for (const selection of [
    { region: 'IND', start: '2025-01-01', end: '2025-12-31' },
    { region: 'IND', state: 'Tamil Nadu', start: '2025-01-01', end: '2025-12-31' },
    { region: null, bbox: [73, 28, 78.5, 33], start: '2001-02-03', end: '2020-10-11' },
    { region: null, polygon: [[73, 28], [78, 28], [75.5, 33]], start: '2001-02-03', end: '2020-10-11' },
  ]) assert.deepEqual(readAddress(writeAddress({ page: 'calendar', selection })), { page: 'calendar', selection, day: null });
});
test('the tab of a date can be opened by a link, but not without its date', () => {
  assert.deepEqual(readAddress('#day?day=2024-11-05'), { page: 'day', selection: null, day: '2024-11-05' });
  assert.equal(readAddress('#day').page, 'calendar');
  assert.equal(readAddress('#day?day=2024-19-45').page, 'calendar');
});
test('a damaged link opens the page without an area', () => {
  assert.deepEqual(readAddress(''), { page: 'overview', selection: null, day: null });
  assert.deepEqual(readAddress('#nowhere'), { page: 'overview', selection: null, day: null });
  assert.deepEqual(readAddress('#map?start=2025-12-31&end=2025-01-01'), { page: 'map', selection: null, day: null });
  assert.equal(readAddress('#map?start=2025-01-01&end=2025-12-31&box=78,28,73,33').selection.bbox, undefined);
  assert.equal(readAddress('#map?start=2025-01-01&end=2025-12-31&polygon=1,2;x,y;3,4').selection.polygon, undefined);
});
