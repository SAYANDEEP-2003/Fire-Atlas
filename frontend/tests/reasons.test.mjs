import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { reasonFor, reasonsOf } from '../src/reasons.ts';

const lands = JSON.parse(readFileSync(new URL('../../backend/fireatlas/reference/countries.geojson', import.meta.url))).features.map(item => item.properties);
const states = JSON.parse(readFileSync(new URL('../../backend/fireatlas/reference/states.json', import.meta.url)));
const day = (iso, ...places) => ({ available: true, day: iso, places: places.map(([name, share]) => ({ name, share })), cells: [], hours: [], strongest: null, night_percent: null });

test('India keeps its rules for each state and month', () => {
  assert.equal(reasonFor('Punjab', 11).key, 'rice');
  assert.equal(reasonFor('Mizoram', 3).key, 'jhum');
  assert.equal(reasonFor('Odisha', 6).key, 'forest');
  assert.equal(reasonFor('Odisha', 8).key, 'unknown');
});

test('every country with land that burns has a likely reason', () => {
  const none = lands.filter(land => reasonFor('', 7, land.code).key === 'unknown').map(land => land.code);
  for (const code of ['USA', 'BRA', 'RUS', 'CHN', 'AUS', 'AGO', 'COD', 'IDN', 'PAK', 'THA', 'UKR', 'GRC', 'MEX', 'IRQ', 'CAN', 'ARG', 'MMR', 'ZMB', 'KAZ', 'NGA']) assert.ok(!none.includes(code), code);
  assert.ok(none.length < 85, none.join(' '));       // small islands and Antarctica
  for (const name of ['Amapá', 'Pará', 'Rondônia']) assert.ok(states.BRA[name], name);
  for (const name of ['Victoria', 'New South Wales', 'Tasmania', 'South Australia', 'Australian Capital Territory']) assert.ok(states.AUS[name], name);
});

test('a country gets the figure of its own part of the world', () => {
  assert.match(reasonFor('Luanda', 7, 'AGO').text, /Africa south of the Equator, 92%/);
  assert.equal(reasonFor('Victoria', 1, 'AUS').key, 'bushfire');
  assert.equal(reasonFor('Northern Territory', 9, 'AUS').key, 'savanna');
  assert.equal(reasonFor('Pará', 9, 'BRA').key, 'clearing');
  assert.equal(reasonFor('Al-Basrah', 9, 'IRQ').key, 'flare');
  assert.equal(reasonFor('Punjab', 11, 'PAK').key, 'rice');
});

test('the whole world adds up its countries', () => {
  const codes = new Map(lands.map(land => [land.name, land.code]));
  const found = reasonsOf(day('2026-08-13', ['Angola', 40], ['Zambia', 20], ['Brazil', 15], ['India', 15], ['Outside all countries', 10]), null, codes);
  assert.deepEqual(found.map(item => [item.key, item.share]), [['savanna', 75], ['unknown', 15], ['coast', 10]]);
  assert.deepEqual(found[0].states, ['Angola', 'Zambia', 'Brazil']);
  assert.doesNotMatch(found[0].text, /%/);
  assert.equal(reasonsOf(day('2026-11-03', ['India', 100]), null, codes)[0].key, 'rice');
});
