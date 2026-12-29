import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { holds, middleOf, newsSearch } from '../src/middle.ts';
import { utcHour } from '../src/zone.ts';

test('the middle of every country lies inside it', () => {
  const land = JSON.parse(readFileSync(new URL('../../backend/fireatlas/reference/countries.geojson', import.meta.url)));
  let known = 0;
  for (const { properties, geometry } of land.features) {
    const rings = geometry.coordinates.map(part => part[0]), middle = middleOf(rings);
    assert.ok(middle && holds(rings, middle), properties.name); known++;
  }
  assert.ok(known > 200);
  assert.equal(middleOf([]), null);
  assert.deepEqual(middleOf([[[0, 0], [4, 0], [4, 2], [0, 2]]]), [2, 1]);
});

test('a time in a zone becomes the nearest hour in UTC, also on the day before or after', () => {
  assert.equal(utcHour('2020-11-05', '14:00', 'Asia/Kolkata'), '2020-11-05T09');        // 8:30
  assert.equal(utcHour('2020-11-05', '02:00', 'Asia/Kolkata'), '2020-11-04T21');
  assert.equal(utcHour('2020-07-05', '20:00', 'America/Los_Angeles'), '2020-07-06T03');
  assert.equal(utcHour('2020-11-05', '06:00', 'UTC'), '2020-11-05T06');
});

test('the link to more news holds the place and the days', () => {
  const link = new URL(newsSearch('São Paulo', '2020-11-03', '2020-11-11'));
  assert.equal(link.host, 'www.google.com');
  assert.match(link.searchParams.get('q'), /^"São Paulo" .* after:2020-11-03 before:2020-11-11$/);
});
