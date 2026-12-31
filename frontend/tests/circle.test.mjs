import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { readDay, readHeading, readmeDay, whatIsWrong, withDay, writeDay } from '../../scripts/circle_calendar.mjs';

const README = readFileSync(new URL('../../README.md', import.meta.url), 'utf8');
const TODAY = Date.UTC(2027, 0, 1) / 86400000;
const GOOD = { error: '', heading: 'Every day from 1\u00a0Nov\u00a02000 to 31\u00a0Dec\u00a02026', world: true, mark: '', days: 9557, satellites: 4 };

test('a day is read as the page and the README write it', () => {
  assert.equal(writeDay(readDay('30 Dec 2026')), '30 December 2026');
  assert.equal(writeDay(readDay('4 Sept 2027')), '4 September 2027');
  assert.equal(readDay('1 January 2027') - readDay('31 December 2026'), 1);
  for (const wrong of ['–', '', '30 Foo 2026', '31 Feb 2027', undefined]) assert.ok(Number.isNaN(readDay(wrong)));
});

test('the README names the day of its picture once, and only that day is changed', () => {
  const day = readmeDay(README), next = withDay(README, day + 1);
  assert.equal(readmeDay(next), day + 1);
  assert.equal(withDay(next, day), README);
  assert.throws(() => readmeDay('no day here'));
  assert.throws(() => readmeDay('It runs to **1 May 2027**. It runs to **2 May 2027**.'));
});

test('a page without all of its data gives no picture', () => {
  assert.equal(whatIsWrong(GOOD, TODAY), '');
  assert.equal(writeDay(readHeading(GOOD.heading).last), '31 December 2026');
  for (const bad of [{ error: 'The server is busy' }, { heading: '' }, { heading: 'Every day from – to –' }, { heading: 'Every day from 1 Mar 2024 to 31 Dec 2026' }, { heading: 'Every day from 1 Nov 2000 to 3 Jan 2027' },
    { world: false }, { mark: 'Made-up data' }, { days: 0 }, { days: 9000 }, { satellites: 3 }]) assert.notEqual(whatIsWrong({ ...GOOD, ...bad }, TODAY), '', JSON.stringify(bad));
});
