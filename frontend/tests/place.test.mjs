import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readAddress, writeAddress } from '../src/address.ts';
import { areaOf, inArea, inDrawing, inRegion, isDrawn, offers, samePlace } from '../src/place.ts';

const india = { region: 'IND', state: 'Punjab', start: '2026-01-01', end: '2026-12-28' }, box = { bbox: [75, 29, 77, 31] };

test('a drawn area keeps its country, and the country comes back with all of it', () => {
  const drawn = inDrawing(india, box, 'IND');
  assert.deepEqual([drawn.region, drawn.state, drawn.home, drawn.start, isDrawn(drawn), areaOf(drawn)], [null, undefined, 'IND', '2026-01-01', true, 'IND']);
  assert.deepEqual([inRegion(drawn, '').region, inRegion(drawn, 'Haryana').state, isDrawn(inRegion(drawn, ''))], ['IND', 'Haryana', false]);
  assert.equal(areaOf(inArea(drawn, null)), null);
});

test('a drawn area is on offer only in its own country, or for the whole world', () => {
  const sketch = { ...box, home: 'IND' };
  assert.equal(offers(india, null), false);
  assert.equal(offers(india, sketch), true);
  assert.equal(offers(inArea(india, 'BRA'), sketch), false);
  assert.equal(offers(inArea(india, null), sketch), true);
  assert.equal(offers(inDrawing(india, box, null), { ...box }), true);
});

test('two places are the same only when every part is', () => {
  assert.equal(samePlace(india, { region: 'IND', state: 'Punjab' }), true);
  assert.equal(samePlace(inArea(india, 'IND'), { region: 'IND', state: '' }), true);
  assert.equal(samePlace(inDrawing(india, box, 'IND'), inDrawing(india, { bbox: [75, 29, 77, 32] }, 'IND')), false);
});

test('the country of a drawn area travels in the address', () => {
  const address = writeAddress({ page: 'calendar', selection: inDrawing(india, box, 'IND') });
  assert.match(address, /box=75,29,77,31&in=IND/);
  const back = readAddress(address).selection;
  assert.deepEqual([back.region, back.home, back.bbox], [null, 'IND', [75, 29, 77, 31]]);
  assert.equal(readAddress('#map?region=IND&start=2026-01-01&end=2026-02-01&in=BRA').selection.home, undefined);
});
