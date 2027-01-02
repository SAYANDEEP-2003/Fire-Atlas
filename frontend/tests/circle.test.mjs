import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { GRID, RING, placeOf, readDay, readHeading, readmeDay, untilStart, whatIsWrong, whatIsWrongThere, withDay, writeDay } from '../../scripts/circle_calendar.mjs';

const README = readFileSync(new URL('../../README.md', import.meta.url), 'utf8');
const TODAY = Date.UTC(2027, 0, 1) / 86400000;
const GOOD = { error: '', heading: 'Every day from 1\u00a0Nov\u00a02000 to 31\u00a0Dec\u00a02026', world: true, mark: '', days: 9557, satellites: 4 };

test('a day is read as the page and the README write it', () => {
  assert.equal(writeDay(readDay('30 Dec 2026')), '30 December 2026');
  assert.equal(writeDay(readDay('4 Sept 2027')), '4 September 2027');
  assert.equal(readDay('1 January 2027') - readDay('31 December 2026'), 1);
  for (const wrong of ['–', '', '30 Foo 2026', '31 Feb 2027', undefined]) assert.ok(Number.isNaN(readDay(wrong)));
});

test('the README names the day of each picture once, and only the day that is meant is changed', () => {
  for (const [of, other] of [[RING, GRID], [GRID, RING]]) {
    const day = readmeDay(README, of), next = withDay(README, day + 1, of);
    assert.equal(readmeDay(next, of), day + 1);
    assert.equal(readmeDay(next, other), readmeDay(README, other));
    assert.equal(withDay(next, day, of), README);
    for (const file of of.files) assert.ok(README.includes(`docs/images/${file}`), file);
  }
  assert.throws(() => readmeDay('no day here', RING));
  assert.throws(() => readmeDay('It runs to **1 May 2027**. It runs to **2 May 2027**.', RING));
});

test('a page without all of its data gives no picture', () => {
  assert.equal(whatIsWrong(GOOD, TODAY), '');
  assert.equal(writeDay(readHeading(GOOD.heading).last), '31 December 2026');
  for (const bad of [{ error: 'The server is busy' }, { heading: '' }, { heading: 'Every day from – to –' }, { heading: 'Every day from 1 Mar 2024 to 31 Dec 2026' }, { heading: 'Every day from 1 Nov 2000 to 3 Jan 2027' },
    { world: false }, { mark: 'Made-up data' }, { days: 0 }, { days: 9000 }, { satellites: 3 }]) assert.notEqual(whatIsWrong({ ...GOOD, ...bad }, TODAY), '', JSON.stringify(bad));
});

test('the burning calendar has to hold India, every year, and the day on which Home ends', () => {
  const until = readDay('1 January 2027'), years = Array.from({ length: 28 }, (_, i) => 2027 - i);
  const good = { error: '', note: '', heading: 'Every day from 1 Nov 2000 to 1 Jan 2027. Arrow keys move by day and by year.', area: 'India', years, picked: 2020, unknown: 26, fire: 9300, newest: true };
  assert.equal(whatIsWrongThere(good, until), '');
  for (const bad of [{ error: 'The server is busy' }, { note: 'The record is still loading: 50%.' }, { heading: '' }, { heading: 'Every day from 1 Nov 2000 to 31 Dec 2026. Arrow keys' }, { heading: 'Every day from 1 Mar 2024 to 1 Jan 2027. Arrow keys' },
    { area: 'Nepal' }, { years: years.slice(1) }, { picked: 2027 }, { unknown: 2000 }, { fire: 100 }, { newest: false }]) assert.notEqual(whatIsWrongThere({ ...good, ...bad }, until), '', JSON.stringify(bad));
});

test('the newest day has the same column in every year', () => {
  assert.equal(placeOf(readDay('1 January 2027')), '0 0h');
  assert.equal(placeOf(readDay('28 February 2027')), '58 0h');
  assert.equal(placeOf(readDay('1 March 2027')), '60 0h');
  assert.equal(placeOf(readDay('31 December 2028')), '365 0h');
});

test('a run that starts up to three hours early waits until 8:07 UTC, and a later one starts at once', () => {
  const at = time => Date.parse(`2027-01-03T${time}:00Z`), known = readDay('1 January 2027');
  assert.equal(untilStart(at('05:07'), known), 180 * 60000);
  assert.equal(untilStart(at('08:00'), known), 7 * 60000);
  assert.equal(untilStart(at('08:07'), known), 0);
  assert.equal(untilStart(at('20:00'), known), 0);
  assert.equal(untilStart(at('03:00'), known), null);      // too early
  assert.equal(untilStart(at('03:00'), known - 1), 0);      // the day before is missing too
  assert.equal(untilStart(at('08:30'), known + 1), null);      // that day has its picture already
  assert.equal(untilStart(Date.parse('2027-01-02T23:50:00Z'), known), null);      // the day is not over yet
});
