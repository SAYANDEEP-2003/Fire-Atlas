import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fitting, meant, readDate, readTime } from '../src/pick.ts';

const COUNTRIES = ['Austria', 'Côte d’Ivoire', 'India', 'Indonesia', 'British Indian Ocean Territory', 'Finland'].map(label => ({ value: label, label }));
const names = list => list.map(option => option.label);

test('typed letters find an option, the best one first, with or without accents', () => {
  assert.deepEqual(names(fitting(COUNTRIES, 'ind')), ['India', 'Indonesia', 'British Indian Ocean Territory']);
  assert.deepEqual(names(fitting(COUNTRIES, 'cote')), ['Côte d’Ivoire']);
  assert.deepEqual(names(fitting(COUNTRIES, 'LAND')), ['Finland']);
  assert.equal(fitting(COUNTRIES, '  ').length, COUNTRIES.length);
  assert.deepEqual(fitting([{ value: '6', label: 'June', also: '6 06' }, { value: '1', label: 'January', also: '1 01' }], '06').map(option => option.value), ['6']);
});

test('leaving a field takes only what can mean one option', () => {
  assert.equal(meant(COUNTRIES, 'ind'), null);
  assert.equal(meant(COUNTRIES, 'india').label, 'India');
  assert.equal(meant(COUNTRIES, 'fin').label, 'Finland');
  assert.equal(meant(COUNTRIES, ''), null);
  assert.equal(meant([{ value: 'a', label: 'Closed', disabled: true }], 'closed'), null);
});

test('dates are read as people write them, with the day before the month', () => {
  for (const text of ['12 Jun 2026', 'June 12, 2026', '12th june 2026', '12/6/2026', '12.06.2026', '2026-06-12', '2026 jun 12']) assert.equal(readDate(text), '2026-06-12', text);
  for (const text of ['', '31 Feb 2026', '12 Jun', '12/13/2026', 'soon', '12 xyz 2026', '1 2 26']) assert.equal(readDate(text), null, text);
  assert.equal(readDate('29 Feb 2024'), '2024-02-29');
});

test('times are read with and without am and pm', () => {
  for (const [text, time] of [['14:35', '14:35'], ['2:35 pm', '14:35'], ['2.35pm', '14:35'], ['2 pm', '14:00'], ['12 am', '00:00'], ['12:05 p.m.', '12:05'], ['1435', '14:35'], ['7:05', '07:05']]) assert.equal(readTime(text), time, text);
  for (const text of ['', '14', '25:00', '13 pm', '7:65', 'noon']) assert.equal(readTime(text), null, text);
});
