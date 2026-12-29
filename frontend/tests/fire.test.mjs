import assert from 'node:assert/strict';
import { test } from 'node:test';
import { around, cellAt, cellsOf, hexagon, honeycomb, pointOf, soft, topValue, unusual } from '../src/map/fire.ts';

test('honeycomb cells are closed shapes, also on the 180 degree line', () => {
  const ring = hexagon(cellAt(75.5, 30.8));
  assert.equal(ring.length, 7); assert.deepEqual(ring[0], ring[6]);
  const wide = hexagon(cellAt(179.99, 10)).map(point => point[0]);
  assert.ok(Math.max(...wide) - Math.min(...wide) < 5);
});
test('the brightest colour belongs to the top value, and nothing is drawn without one', () => {
  const rows = [['8460145ffffffff', 4, 40, 10], ['8460147ffffffff', 0, 1, .1]];
  assert.deepEqual(cellsOf(rows, 'viirs').map(row => row[1]), [40, 1]); assert.deepEqual(cellsOf(rows, 'modis').map(row => row[1]), [4, 0]);
  const drawn = honeycomb(cellsOf(rows, 'harmonized'), 10, (_, part) => String(part)).features;
  assert.equal(drawn.length, 1); assert.equal(drawn[0].properties.color, '1');
  assert.equal(honeycomb(cellsOf(rows, 'viirs'), 0, () => '').features.length, 0);
  assert.equal(soft([[75, 30, 0, 5, 2]], 'modis', 10).features.length, 0);
});
test('a hot spot from a map piece keeps its time and its confidence', () => {
  const point = pointOf([75.5, 30.8, 2, 12.5, 20032, 497, 101, 0, .24]);
  assert.deepEqual([point.satellite, point.sensor, point.acq_datetime, point.confidence, point.daynight], ['Suomi NPP', 'VIIRS', '2024-11-05T08:17:00Z', 'nominal', 'D']);
  assert.equal(pointOf([0, 0, 0, null, 0, 0, 84, 1, 1]).confidence, '84%');
});
test('unusual places add up to the same sum in both sizes', () => {
  const cells = [{ west: 75, south: 30, difference: 8 }, { west: 75.25, south: 30.25, difference: -3 }, { west: 76, south: 30, difference: 1 }];
  const { far, near } = unusual(cells, true), sum = list => Math.round(list.reduce((a, b) => a + b, 0) * 1e6) / 1e6;
  assert.equal(sum(far.map(row => row[4])), 6); assert.equal(sum(near.map(cell => cell[1])), 6); assert.equal(far.length, 2);
  assert.equal(unusual(cells, false).near.length, 0);
  assert.equal(topValue([]), 0); assert.equal(topValue([3, 9, 1]), 9);
});
test('the fire around a place is counted across the 180 degree line', () => {
  assert.equal(around([[179.75, 0, 0, 0, 2], [-179.75, 0, 0, 0, 3], [170, 0, 0, 0, 9]], 'harmonized', 180, 0, 1), 5);
});
