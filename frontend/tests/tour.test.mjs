import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { beginOf, CHAPTERS, STOPS } from '../src/tour.ts';

const files = readdirSync(new URL('../src', import.meta.url), { recursive: true }).filter(name => /\.tsx?$/.test(name) && !/tour\./i.test(name));
const code = files.map(name => readFileSync(new URL(`../src/${name}`, import.meta.url), 'utf8')).join('\n');

test('every page and the flame have their part in the tour', () => {
  assert.deepEqual([...new Set(STOPS.map(stop => stop.page))].sort(), ['calendar', 'compare', 'day', 'downloads', 'home', 'map', 'overview', 'scale']);
  assert.ok(STOPS.some(stop => /microphone/.test(stop.text)) && STOPS.some(stop => stop.at[0] === '.guide-window'));
  assert.deepEqual([beginOf(0), STOPS[beginOf(2)].title], [0, CHAPTERS[2].stops[0].title]);
});

test('what the tour points at is on the pages', () => {
  const missing = STOPS.flatMap(stop => [...stop.at, ...(stop.first ?? []).map(([at]) => at)]).filter(at => at.startsWith('panel:') ? !code.includes(at.slice(6)) : (at.match(/\.[a-z][a-z-]+/g) ?? []).some(name => !name.startsWith('.maplibregl') && !code.includes(name.slice(1))));
  assert.deepEqual(missing, []);
});

test('the button with three lines says Expand or Collapse, on the map and in the tour', () => {
  assert.match(code, /className="map-tools-size" aria-expanded=\{!slim\}.*<span>\{slim \? 'Expand' : 'Collapse'\}<\/span>/);
  assert.ok(STOPS.some(stop => /Expand/.test(stop.text) && /Collapse/.test(stop.text)));
});

test('the texts are short enough for a phone and name no old button', () => {
  for (const stop of STOPS) assert.ok(stop.text.length < 300 && !/\bShape\b|arrows above|[—–]/.test(stop.text), stop.title);
});
